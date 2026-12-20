import unittest
from unittest.mock import patch
import sqlite3
from test_desk import run

class FamilyFlow(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.addCleanup(self.db.close)
        run(self.db,'start')

    def proposal(self):
        return run(self.db,'propose','DEMO-001','SANTA-100','SAT-1615')

    def move(self):
        run(self.db,'book')
        run(self.db,'later')
        pid=self.proposal()['id']
        run(self.db,'apply',pid)
        return pid

    def test_first_click_and_time_gate(self):
        with self.assertRaises(ValueError): self.proposal()
        b=run(self.db,'book')
        self.assertEqual(b,run(self.db,'book'))
        self.assertEqual(b['greeting']['theme'],'Christmas Eve')
        with self.assertRaises(ValueError): self.proposal()
        with self.assertRaises(ValueError): run(self.db,'prepare')

    def test_missing_audio_keeps_visit(self):
        self.move()
        with patch('desk.EXPECTED','wrong'),self.assertRaises(ValueError): run(self.db,'prepare')
        b=run(self.db,'status','SANTA-100')
        self.assertEqual((b['slot'],b['greeting']['state']),('SAT-1615','queued'))

    def test_repeat_everything(self):
        pid=self.move()
        g=run(self.db,'prepare')['greeting']
        with self.assertRaises(ValueError): run(self.db,'release',pid)
        with patch('desk.EXPECTED','changed'),self.assertRaises(ValueError): run(self.db,'release',g['review'])
        for _ in range(2):
            run(self.db,'apply',pid)
            run(self.db,'prepare')
            b=run(self.db,'release',g['review'])
            self.assertEqual((b['credit_cents'],b['payment_ref'],b['simulated_confirmations'],b['greeting']['deliveries']),(2500,'DEMO-PAY-100',1,1))
