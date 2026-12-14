"""validate_data.py's quality notes must not erase what people or other scripts wrote in a note,
must leave protected cells alone, and must take back a hint once its cell is fixed."""
import sys
import unittest
from unittest import mock

with mock.patch.object(sys, 'argv', ['validate_data.py']):  # it parses its arguments on import
    import validate_data


class FakeSheet:
    id = 7

    def __init__(self, header, notes):
        self.header, self.notes, self.written = header, notes, None

    def row_values(self, row):
        return self.header

    def get_notes(self, default_empty_value=''):
        return self.notes

    def update_notes(self, notes):
        self.written = notes


class FakeSpreadsheet:
    """Protected ranges as the Sheets API returns them: zero-based, end-exclusive."""

    def __init__(self, protected=(), fail=False):
        self.protected, self.fail = list(protected), fail

    def list_protected_ranges(self, sheet_id):
        if self.fail:
            raise RuntimeError('the API refused')
        return self.protected

    def list_named_ranges(self):
        return []


# Rows 2 and 3 (zero-based 1 to 2) are protected, as the explanation rows and ui_0 are in the Sheet.
PROTECT_ROWS_2_TO_3 = {'range': {'sheetId': 7, 'startRowIndex': 1, 'endRowIndex': 3}}


def run(row_notes, notes, protected=(), fail=False):
    sheet = FakeSheet(['Project ID', 'License'], notes)
    with mock.patch.object(validate_data, 'get_gsheet_client',
                           return_value=(None, FakeSpreadsheet(protected, fail), sheet)), \
            mock.patch('builtins.print'):
        validate_data.write_notes_to_sheet(row_notes, 'creds.json')
    return sheet.written


def write(existing_note):
    # The first project is on row 3, after the header and the explanation row.
    written = run({0: {validate_data.COL_LICENSE: 'New hint.'}}, [[''], [''], ['', existing_note]])
    return written['B3']


class QualityNoteTests(unittest.TestCase):
    def test_a_second_run_keeps_a_persons_note_and_a_keep_pin(self):
        self.assertEqual(write('Agreed with the partner. [Keep]\n\n[Auto-check] Old hint.'),
                         'Agreed with the partner. [Keep]\n\n[Auto-check] New hint.')

    def test_keeps_the_record_of_a_source_correction(self):
        self.assertEqual(write('[Source check] 2026-10-12: Was "MIT".\n\n[Auto-check] Old hint.'),
                         '[Source check] 2026-10-12: Was "MIT".\n\n[Auto-check] New hint.')

    def test_a_first_run_still_appends_to_a_persons_note(self):
        self.assertEqual(write('Agreed with the partner.'), 'Agreed with the partner.\n\n[Auto-check] New hint.')


class ProtectedCellTests(unittest.TestCase):
    """One note on a protected cell used to make the API refuse the whole batch, so no hint reached
    the Sheet at all."""

    def test_a_hint_for_a_protected_cell_is_left_out_and_the_others_are_written(self):
        written = run({0: {validate_data.COL_LICENSE: 'On ui_0.'}, 1: {validate_data.COL_LICENSE: 'On ui_1.'}},
                      [[''], [''], [''], ['']], protected=[PROTECT_ROWS_2_TO_3])
        self.assertEqual(written, {'B4': '[Auto-check] On ui_1.'})

    def test_a_protected_cell_keeps_its_old_hint(self):
        written = run({}, [[''], [''], ['', '[Auto-check] Old.'], ['', '[Auto-check] Old.']],
                      protected=[PROTECT_ROWS_2_TO_3])
        self.assertEqual(written, {'B4': ''})

    def test_nothing_is_written_when_the_protection_cannot_be_read(self):
        self.assertIsNone(run({1: {validate_data.COL_LICENSE: 'Hint.'}}, [[''], [''], [''], ['']], fail=True))


class FixedCellTests(unittest.TestCase):
    """A hint stays only while its finding does."""

    def test_a_fixed_cell_loses_its_old_hint(self):
        self.assertEqual(run({}, [[''], [''], ['', '[Auto-check] Old.']]), {'B3': ''})

    def test_taking_back_a_hint_keeps_a_persons_note_and_a_source_record(self):
        note = 'Agreed with the partner.\n\n[Source check] 2026-10-12: Was "MIT".\n\n[Auto-check] Old.'
        self.assertEqual(run({}, [[''], [''], ['', note]]),
                         {'B3': 'Agreed with the partner.\n\n[Source check] 2026-10-12: Was "MIT".'})

    def test_a_keep_line_under_an_old_hint_stays(self):
        self.assertEqual(run({}, [[''], [''], ['', '[Auto-check] Old.\nChecked by hand. [Keep]']]),
                         {'B3': 'Checked by hand. [Keep]'})

    def test_the_header_row_is_never_touched(self):
        self.assertIsNone(run({}, [['', '[Auto-check] Not ours to clear.'], ['']]))

    def test_an_unchanged_hint_is_not_written_again(self):
        self.assertIsNone(run({0: {validate_data.COL_LICENSE: 'Same.'}}, [[''], [''], ['', '[Auto-check] Same.']]))


class UncheckedLinkTests(unittest.TestCase):
    def test_a_link_hint_stays_when_the_links_were_not_checked(self):
        sheet = FakeSheet(['Project ID', 'Dataset Link', 'License'],
                          [[''], [''], ['', '[Auto-check] Flagged link.', '[Auto-check] Old.']])
        with mock.patch.object(validate_data, 'get_gsheet_client',
                               return_value=(None, FakeSpreadsheet(), sheet)), mock.patch('builtins.print'):
            validate_data.write_notes_to_sheet({}, 'creds.json', links_checked=False)
        self.assertEqual(sheet.written, {'C3': ''})


class ColumnTests(unittest.TestCase):
    def test_a_model_link_hint_reaches_the_sheets_current_model_link_column(self):
        sheet = FakeSheet(['Project ID', 'Access to AI Model /Software / AI System [link]'], [[''], [''], ['']])
        with mock.patch.object(validate_data, 'get_gsheet_client',
                               return_value=(None, FakeSpreadsheet(), sheet)), mock.patch('builtins.print'):
            validate_data.write_notes_to_sheet({0: {validate_data.COL_USECASE_LINKS: 'Check it.'}}, 'creds.json')
        self.assertEqual(sheet.written, {'B3': '[Auto-check] Check it.'})

if __name__ == '__main__':
    unittest.main()
