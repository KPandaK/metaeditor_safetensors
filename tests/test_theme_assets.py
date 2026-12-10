"""The images the dark theme's stylesheet draws its arrows with."""

import re

import pytest
from PySide6.QtCore import QFile

from metaeditor_safetensors import resources_rc  # noqa: F401  (registers ":/")
from metaeditor_safetensors.models.theme import Theme
from metaeditor_safetensors.services.utility import get_package_root

CHEVRON_DOWN = ":/assets/chevron-down.svg"
CHEVRON_UP = ":/assets/chevron-up.svg"


@pytest.mark.parametrize("path", [CHEVRON_DOWN, CHEVRON_UP])
def test_the_chevrons_are_compiled_into_the_resources(path):
    assert QFile(path).exists()


@pytest.mark.parametrize(
    "selector, path",
    [
        ("QComboBox::down-arrow", CHEVRON_DOWN),
        ("QSpinBox::down-arrow", CHEVRON_DOWN),
        ("QSpinBox::up-arrow", CHEVRON_UP),
        ("QHeaderView::down-arrow", CHEVRON_DOWN),
        ("QHeaderView::up-arrow", CHEVRON_UP),
    ],
)
def test_the_dark_theme_draws_its_arrows_with_the_chevrons(selector, path):
    qss = Theme.from_directory(get_package_root() / "themes" / "dark").get_qss()
    rules = re.findall(rf"^{re.escape(selector)}\s*\{{(.*?)\}}", qss, re.M | re.S)

    assert len(rules) == 1
    assert f"image: url({path});" in rules[0]
