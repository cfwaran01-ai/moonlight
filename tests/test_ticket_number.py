import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest import TestCase, main

numbering = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                               'addons/moonlight_kitchen/ticket_number.py'))
business_month = numbering['business_month']
short_reference = numbering['short_reference']


class TicketNumber(TestCase):
    def test_month_boundary_in_moonlight_timezone(self):
        self.assertEqual(business_month(datetime(2027, 1, 31, 20, 59, 59)), '2027-01')
        self.assertEqual(business_month(datetime(2027, 1, 31, 21)), '2027-02')
        self.assertEqual(business_month(datetime(2027, 12, 31, 21, tzinfo=timezone.utc)), '2028-01')

    def test_padding_and_overflow(self):
        self.assertEqual(short_reference('2027-01', 1), '27.01.001')
        self.assertEqual(short_reference('2027-01', 999), '27.01.999')
        self.assertEqual(short_reference('2027-01', 1000), '27.01.1000')
        self.assertEqual(short_reference('2027-02', 1), '27.02.001')


if __name__ == '__main__':
    main()
