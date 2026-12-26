"""The program carries its own name, keeps the credit it owes and keeps what people saved."""
import json
import tempfile
import unittest
from pathlib import Path

import desktop_web

ROOT = desktop_web.ROOT
ADDRESS = 'https://gedox-dtf-studio.vercel.app'


def read(name):
    return (ROOT / name).read_text(encoding='utf-8')


class NombrePropio(unittest.TestCase):
    def test_every_screen_says_the_new_name(self):
        for name in ('web/index.html', 'web/manual.html', 'web/manifest.webmanifest',
                     'desktop_web.py', 'instalar.ps1', 'README.md'):
            text = read(name)
            self.assertIn('Gedox DTF Studio', text, name)
            self.assertNotIn('Espadan DTF Studio', text.replace('Espadan DTF Studio.lnk', ''), name)
        self.assertEqual(json.loads(read('web/manifest.webmanifest'))['short_name'], 'Gedox DTF')

    def test_launchers_and_icon_carry_the_new_name(self):
        for name in ('Ejecutar Gedox.bat', 'Instalar Gedox.bat', 'gedox.ico'):
            self.assertTrue((ROOT / name).is_file(), name)
        for name in ('Ejecutar Espadan.bat', 'Instalar Espadan.bat', 'espadan.ico'):
            self.assertFalse((ROOT / name).exists(), name)

    def test_the_new_address_is_the_one_offered(self):
        for name in ('README.md', 'instalar.ps1'):
            self.assertIn(ADDRESS, read(name), name)
            self.assertNotIn('espadan-dtf-studio.vercel.app', read(name), name)

    def test_downloaded_files_are_named_after_the_program(self):
        text = read('web/app.js')
        for name in ('tira_de_prueba_gedox.png', 'gedox_varios.zip', 'mis_preajustes_gedox.json'):
            self.assertIn(name, text)

    def test_the_old_desktop_icon_is_cleared_away(self):
        script = read('instalar.ps1')
        self.assertRegex(script, r"Remove-Item[^\n]*\$old")
        self.assertIn("'Espadan DTF Studio.lnk'", script)


class CreditoYLicencia(unittest.TestCase):
    def test_license_keeps_the_original_author(self):
        text = read('LICENSE')
        self.assertIn('Iman Shirani', text)
        self.assertIn('Permission is hereby granted, free of charge', text)
        self.assertIn('Iman Shirani', read('README.md'))

    def test_nobody_elses_donation_button_is_left(self):
        for name in ('README.md', 'halftone_ui.py', 'style.py'):
            text = read(name).lower()
            self.assertNotIn('paypal', text, name)
            self.assertNotIn('donate', text, name)
        self.assertNotIn('imanshirani/Espadan-DTF-Studio', read('halftone_ui.py'))


class LoGuardadoNoSePierde(unittest.TestCase):
    def test_saved_presets_move_to_the_new_folder(self):
        with tempfile.TemporaryDirectory() as home:
            old = Path(home) / '.espadan-ventana'
            old.mkdir()
            (old / 'preajuste').write_text('mio')
            folder = desktop_web.profile_folder(Path(home))
            self.assertEqual(folder.name, '.gedox-ventana')
            self.assertEqual((folder / 'preajuste').read_text(), 'mio')
            self.assertFalse(old.exists())

    def test_a_folder_in_use_is_left_where_it_is(self):
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / '.espadan-ventana').mkdir()

            def busy(*_):
                raise OSError('en uso')
            original, Path.rename = Path.rename, busy
            try:
                folder = desktop_web.profile_folder(Path(home))
            finally:
                Path.rename = original
            self.assertEqual(folder.name, '.espadan-ventana')

    def test_new_computer_starts_in_the_new_folder(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(desktop_web.profile_folder(Path(home)).name, '.gedox-ventana')


if __name__ == '__main__':
    unittest.main()
