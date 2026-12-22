import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import rixvox_birthplace_data as data
import train_rixvox_birthplace as runner
import training_state as state


class BirthplaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def test_exact_identity_links_conflicts_and_multiple_birthplaces(self):
        aliases, births = data.person_links(
            [{'person_id': 'a', 'riksdagen_id': '1'}, {'person_id': 'b', 'riksdagen_id': '2'}],
            [{'person_id': 'a', 'link': 'http://www.wikidata.org/entity/Q1'},
             {'person_id': 'a', 'link': 'http://www.wikidata.org/entity/Q2'},
             {'person_id': 'b', 'link': 'http://www.wikidata.org/entity/Q3'}])
        self.assertEqual(births, {'b': 'Q3'})
        self.assertEqual(data.resolve_person('a', '1', aliases), 'a')
        self.assertEqual(data.resolve_person('', '2', aliases), 'b')
        self.assertIsNone(data.resolve_person('a', '2', aliases))

    def test_coordinates_exclude_non_earth_and_ambiguous_points(self):
        def claim(latitude, rank='normal', globe='Q2'):
            return {'rank': rank, 'mainsnak': {'datavalue': {'value': {
                'latitude': latitude, 'longitude': 15, 'globe': 'http://www.wikidata.org/entity/' + globe}}}}
        self.assertIsNone(data.coordinate({'claims': {'P625': [claim(60), claim(61)]}}))
        self.assertEqual(data.coordinate({'claims': {'P625': [claim(60), claim(61, 'preferred')]}}), [61, 15])
        self.assertIsNone(data.coordinate({'claims': {'P625': [claim(60, globe='Q405')]}}))

    def add_clip(self, connection, clip, person, split, digest):
        vector = np.arange(26, dtype='<f4').tobytes()
        connection.execute('INSERT INTO clips VALUES (?,?,?,?,?,?,?)', (clip, person, split, 60., 15., digest, vector))

    def test_deduplication_excludes_both_speakers_and_exports_disjoint_splits(self):
        connection = data.feature_database(self.root / 'cache.sqlite3', 'binding')
        self.addCleanup(connection.close)
        registry = {'people': {'a': {}, 'b': {}, 'c': {}, 'd': {}}}
        with connection:
            self.add_clip(connection, '1', 'a', 'train', 'same')
            self.add_clip(connection, '2', 'a', 'train', 'same')
            self.add_clip(connection, '3', 'b', 'validation', 'unique-b')
            self.add_clip(connection, '4', 'c', 'test', 'unique-c')
            self.add_clip(connection, '5', 'a', 'train', 'conflict')
            self.add_clip(connection, '6', 'd', 'test', 'conflict')
        result = runner.export_dataset(self.root, connection, registry, 'binding')
        self.assertEqual(result['after_deduplication'], 3)
        matrices = [np.load(self.root / result['arrays'][s]['file']) for s in runner.SPLITS]
        self.assertEqual([len(m) for m in matrices], [1, 1, 1])
        self.assertEqual(len({int(m[0, -1]) for m in matrices}), 3)
        self.assertEqual(runner.export_dataset(self.root, connection, registry, 'binding'), result)
        (self.root / result['arrays']['train']['file']).write_bytes(b'corrupted')
        with self.assertRaises(ValueError):
            runner.export_dataset(self.root, connection, registry, 'binding')

    def fixture_matrix(self):
        rng = np.random.default_rng(42)
        x = rng.normal(size=(19, 26))
        y = rng.normal(size=(19, 2)) + [60, 15]
        return np.column_stack((x, y, np.arange(19)))

    def test_batch_resume_and_named_bookmark_match_uninterrupted_weights(self):
        matrix = self.fixture_matrix()
        scalers = {'x': StandardScaler().fit(matrix[:, :26]), 'y': StandardScaler().fit(matrix[:, 26:28])}
        config = {'epochs': 3, 'batch_size': 4, 'seed': 42, 'bookmark_every': 3}
        complete = runner.fit(self.root / 'complete', matrix, scalers, 'binding', config)
        partial = runner.fit(self.root / 'resumed', matrix, scalers, 'binding', config, max_new_batches=7)
        self.assertEqual(partial['step'], 7)
        # A torn or corrupted newest file falls back to the previous verified batch.
        (self.root / 'resumed/checkpoint.bin').write_bytes(b'broken')
        resumed = runner.fit(self.root / 'resumed', matrix, scalers, 'binding', config)
        mark = state.read_snapshot(self.root / 'complete/bookmarks/epok-001.bin')
        fork = runner.fit(self.root / 'from-bookmark', matrix, scalers, 'binding', config, initial=mark)
        for result in (resumed, fork):
            self.assertEqual(result['step'], 15)
            for expected, actual in zip(complete['models'], result['models']):
                np.testing.assert_array_equal(expected.coef_, actual.coef_)
                np.testing.assert_array_equal(expected.intercept_, actual.intercept_)
                self.assertEqual(expected.t_, actual.t_)

    def test_scaling_resumes_without_counting_a_chunk_twice(self):
        matrix = self.fixture_matrix()
        original_save = runner.save_checkpoint
        def interrupted(path, value):
            original_save(path, value)
            raise KeyboardInterrupt()
        with patch.object(runner, 'EXPORT_BATCH', 5):
            with patch.object(runner, 'save_checkpoint', side_effect=interrupted):
                with self.assertRaises(KeyboardInterrupt):
                    runner.fit_scalers(self.root, matrix, 'binding')
            result = runner.fit_scalers(self.root, matrix, 'binding')
        self.assertEqual(result['offset'], len(matrix))
        self.assertEqual(result['x'].n_samples_seen_, len(matrix))
        np.testing.assert_allclose(result['x'].mean_, matrix[:, :26].mean(axis=0))

    def test_interruption_after_committed_epoch_recreates_missing_bookmark(self):
        matrix = self.fixture_matrix()
        scalers = {'x': StandardScaler().fit(matrix[:, :26]), 'y': StandardScaler().fit(matrix[:, 26:28])}
        config = {'epochs': 2, 'batch_size': 4, 'seed': 42, 'bookmark_every': 100}
        with patch.object(runner, 'bookmark', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                runner.fit(self.root, matrix, scalers, 'binding', config)
        self.assertEqual(state.read_snapshot(self.root / 'checkpoint.bin')['step'], 5)
        self.assertFalse((self.root / 'bookmarks/epok-001.bin').exists())
        runner.fit(self.root, matrix, scalers, 'binding', config)
        self.assertEqual(state.read_snapshot(self.root / 'bookmarks/epok-001.bin')['step'], 5)

    def test_cache_rejects_changed_run(self):
        connection = data.feature_database(self.root / 'cache.sqlite3', 'a')
        connection.close()
        with self.assertRaises(ValueError):
            data.feature_database(self.root / 'cache.sqlite3', 'b')

    def test_normal_entry_point_from_fresh_directory_without_existing_pilots(self):
        people, aliases, rows = {}, {}, []
        for index in range(12):
            person = f'person-{index}'
            split = runner.SPLITS[index % 3]
            people[person] = {'coordinates': [56 + index / 2, 12 + index / 3], 'split': split}
            aliases[person] = [person]
            samples = (np.sin(np.arange(96000) * (200 + index * 23) * 2 * np.pi / 16000) * 12000).astype('<i2')
            output = io.BytesIO()
            with wave.open(output, 'wb') as wav:
                wav.setparams((1, 2, 16000, 0, 'NONE', ''))
                wav.writeframes(samples.tobytes())
            rows.append({'audio': {'bytes': output.getvalue()}, 'speaker_id': person, 'riksdagen_id': '',
                         'duration': 6000, 'is_silence': False, 'lang_prob_sv': 1., 'wer_whisper': 0.})
        source = self.root / 'fixture.parquet'
        pq.write_table(pa.Table.from_pylist(rows), source, row_group_size=4)
        directory = self.root / 'run'
        directory.mkdir()
        state.write_json(directory / 'catalogue.json', {0: {'path': str(source), 'size': source.stat().st_size}})
        def local_parquet(item):
            stream = Path(item['path']).open('rb')
            return stream, pq.ParquetFile(stream)
        args = ['--run-dir', str(directory), '--shards', '0', '--epochs', '2', '--batch-size', '3']
        with patch.object(data, 'load_people', return_value={'people': people, 'aliases': aliases}), \
                patch.object(data, 'open_parquet', side_effect=local_parquet):
            runner.main(args)
            before = (directory / 'checkpoint.bin').read_bytes()
            runner.main(args)
            self.assertEqual(before, (directory / 'checkpoint.bin').read_bytes())
            runner.main(args + ['--resume-from', 'epok-001'])
            self.assertEqual(before, (directory / 'checkpoint.bin').read_bytes())
            self.assertTrue((directory / 'restarts/epok-001/report.json').exists())
        report = state.read_json(directory / 'report.json')
        self.assertEqual(report['status'], 'complete')
        self.assertEqual(report['test']['speakers'], 4)
        self.assertEqual(report['data']['after_deduplication'], 12)


if __name__ == '__main__':
    unittest.main()
