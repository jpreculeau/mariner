from unittest import TestCase
from unittest.mock import patch

from pyexpect import expect

from mariner.server.resin import resin_figures


def _prices(per_litre=None, per_kg=None):  # type: ignore
    return (
        patch("mariner.config.get_resin_price_per_litre", return_value=per_litre),
        patch("mariner.config.get_resin_price_per_kg", return_value=per_kg),
    )


class ResinFiguresTest(TestCase):
    def _figures(self, volume, weight, per_litre=None, per_kg=None):  # type: ignore
        litre, kg = _prices(per_litre, per_kg)
        with litre, kg:
            return resin_figures(volume, weight)

    def test_no_price_means_no_cost(self) -> None:
        expect(self._figures(7.77, 8.54)).to_equal(
            {
                "resin_volume_ml": 7.77,
                "resin_weight_g": 8.54,
                "resin_cost": None,
                "resin_currency": None,
            }
        )

    def test_a_currency_goes_with_a_cost_and_only_with_one(self) -> None:
        with patch("mariner.config.get_resin_currency", return_value="EUR"):
            paid = self._figures(7.77, 8.54, per_kg=50.0)
            free = self._figures(7.77, 8.54)
        expect((paid["resin_currency"], free["resin_currency"])).to_equal(("EUR", None))

    def test_cost_by_weight(self) -> None:
        figures = self._figures(7.77, 8.54, per_kg=50.0)
        expect(figures["resin_cost"]).to_equal(0.43)

    def test_cost_by_volume(self) -> None:
        figures = self._figures(7.77, 8.54, per_litre=60.0)
        expect(figures["resin_cost"]).to_equal(0.47)

    def test_the_weight_price_comes_first_when_both_are_set(self) -> None:
        figures = self._figures(7.77, 8.54, per_litre=60.0, per_kg=50.0)
        expect(figures["resin_cost"]).to_equal(0.43)

    def test_a_price_per_kg_is_not_used_without_a_weight(self) -> None:
        figures = self._figures(10.0, 0.0, per_litre=60.0, per_kg=50.0)
        expect(figures["resin_cost"]).to_equal(0.6)
        expect(figures["resin_weight_g"]).to_equal(None)

    def test_nothing_known_gives_nothing(self) -> None:
        expect(self._figures(0.0, 0.0, per_litre=60.0, per_kg=50.0)).to_equal(
            {
                "resin_volume_ml": None,
                "resin_weight_g": None,
                "resin_cost": None,
                "resin_currency": None,
            }
        )


class ResinCostFiniteTest(TestCase):
    def test_an_absurd_price_gives_no_cost(self) -> None:
        litre, kg = _prices(None, 1e308)
        with litre, kg:
            figures = resin_figures(7.77, 1854.0)
        expect(figures["resin_cost"]).to_equal(None)
