"""Plot temperatures keep at most one decimal."""

from source_extract.review.round_plot_temperature import round_plot_temperature


def test_plot_temperature_keeps_one_decimal() -> None:
    assert round_plot_temperature(8.142776039304607) == 8.1
    assert round_plot_temperature(-21.686800542842096) == -21.7
    assert round_plot_temperature(-20.0) == -20
    assert round_plot_temperature(116.7) == 116.7
