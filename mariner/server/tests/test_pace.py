from pyexpect import expect
from unittest import TestCase

from mariner.server.pace import LayerPace


class LayerPaceTest(TestCase):
    def test_too_few_layers_give_no_pace(self) -> None:
        pace = LayerPace()
        expect(pace.seconds_per_layer()).to_equal(None)
        for layer in range(1, 5):
            pace.observe(layer, now=10.0 * layer)
        # Four layers seen, three crossed: not enough to tell.
        expect(pace.seconds_per_layer()).to_equal(None)

    def test_a_steady_print_gives_its_pace(self) -> None:
        pace = LayerPace()
        for layer in range(1, 8):
            pace.observe(layer, now=100.0 + 8.0 * layer)
        expect(pace.seconds_per_layer()).to_equal(8.0)

    def test_the_same_layer_seen_again_changes_nothing(self) -> None:
        pace = LayerPace()
        for layer in range(1, 8):
            pace.observe(layer, now=10.0 * layer)
            pace.observe(layer, now=10.0 * layer + 4.0)
        expect(pace.seconds_per_layer()).to_equal(10.0)

    def test_only_the_latest_layers_count(self) -> None:
        pace = LayerPace()
        # Slow at first (bottom layers), then fast.
        now = 0.0
        for layer in range(1, 21):
            now += 40.0
            pace.observe(layer, now)
        for layer in range(21, 61):
            now += 5.0
            pace.observe(layer, now)
        expect(pace.seconds_per_layer()).to_equal(5.0)

    def test_going_back_a_layer_starts_over(self) -> None:
        pace = LayerPace()
        for layer in range(1, 9):
            pace.observe(layer, now=10.0 * layer)
        pace.observe(1, now=500.0)
        expect(pace.seconds_per_layer()).to_equal(None)

    def test_clear_forgets_everything(self) -> None:
        pace = LayerPace()
        for layer in range(1, 9):
            pace.observe(layer, now=10.0 * layer)
        pace.clear()
        expect(pace.seconds_per_layer()).to_equal(None)
