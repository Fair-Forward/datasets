"""validate_data.py flags Data Type cells that use a value outside the catalog's tag vocabulary."""
import sys
import unittest
from unittest import mock

with mock.patch.object(sys, 'argv', ['validate_data.py']):  # it parses its arguments on import
    import validate_data


class DataTypeNoteTests(unittest.TestCase):
    def test_known_values_need_no_note(self):
        self.assertIsNone(validate_data.data_type_note('Satellite Imagery, Geospatial, Images'))
        self.assertIsNone(validate_data.data_type_note('Drone Imagery; Tabular'))

    def test_unknown_values_are_named_with_the_valid_list(self):
        note = validate_data.data_type_note('Geospatial/Remote Sensing, Meterological')
        self.assertIn("'Geospatial/Remote Sensing'", note)
        self.assertIn("'Meterological'", note)
        self.assertIn('Valid entries: Drone Imagery, Geospatial, Images', note)

    def test_satellite_needs_geospatial(self):
        self.assertIn('add Geospatial', validate_data.data_type_note('Satellite Imagery, Tabular'))

    def test_drone_alone_is_fine(self):
        self.assertIsNone(validate_data.data_type_note('Drone Imagery'))

    def test_empty_cell_gets_no_note(self):
        self.assertIsNone(validate_data.data_type_note(''))
        self.assertIsNone(validate_data.data_type_note(float('nan')))


if __name__ == '__main__':
    unittest.main()
