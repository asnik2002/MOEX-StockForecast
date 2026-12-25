import json
import unittest
from unittest.mock import MagicMock
from chartpro.cache import AggregateCache, identity

class CacheCollisionTests(unittest.TestCase):
    def setUp(self):
        self.repo = MagicMock()
        self.repo.background = None
        self.connection = self.repo.connect.return_value.__enter__.return_value
        self.cache = AggregateCache.__new__(AggregateCache)
        self.cache.repo = self.repo

    def collision(self):
        seen = {}
        for day in range(129):
            slot, key = identity("fixture", day, day+1, 1440, [])
            if slot in seen:
                return slot, seen[slot], key
            seen[slot] = key
        self.fail("Expected collision")

    def batch(self, rows):
        self.assertTrue(self.cache.put_tiles(rows))
        sql, params = self.connection.execute.call_args.args
        self.assertIn("old.cache_key<>excluded.cache_key OR old.publication<=excluded.publication", sql)
        return json.loads(params[0])

    def test_distinct_key_lower_revision_can_replace(self):
        slot, a, b = self.collision()
        rows = self.batch([(slot,a,100,{"value":1}),(slot,b,1,{"value":2})])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["cache_key"],b)
        self.assertEqual(rows[0]["publication"],1)

    def test_same_key_older_revision_cannot_replace(self):
        slot,a,_ = self.collision()
        rows = self.batch([(slot,a,100,{"value":1}),(slot,a,1,{"value":2})])
        self.assertEqual(rows[0]["publication"],100)

    def test_same_key_new_revision_replaces(self):
        slot,a,_ = self.collision()
        rows = self.batch([(slot,a,1,{"value":1}),(slot,a,100,{"value":2})])
        self.assertEqual(rows[0]["publication"],100)

    def test_single_write_uses_key_aware_predicate(self):
        self.connection.execute.return_value.fetchone.return_value = (1,)
        self.assertTrue(self.cache.put("fixture",0,1,1440,[],{"publication":1}))
        sql,_ = self.connection.execute.call_args.args
        self.assertIn("old.cache_key<>excluded.cache_key OR old.publication<=excluded.publication",sql)

    def test_empty_batch_does_not_connect(self):
        self.repo.reset_mock()
        self.assertFalse(self.cache.put_tiles([]))
        self.repo.connect.assert_not_called()
