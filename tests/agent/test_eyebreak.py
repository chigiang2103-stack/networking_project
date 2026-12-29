from ogk_core.eyebreak import EyeBreak


def test_due_after_20_minutes_of_use_and_again_20_minutes_later():
    eyes = EyeBreak()
    assert [sec for sec in range(1, 3600) if eyes.tick(1, True)] == [1200, 2400]
