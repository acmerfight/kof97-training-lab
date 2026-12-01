import pytest

from koflab.doctor import main


@pytest.mark.arcade
def test_real_mame_round_and_transition():
    main()
