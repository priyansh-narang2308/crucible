def test_double():
    from click._spike import double

    assert double(21) == 42


def test_triple():
    from click._spike import triple

    assert triple(5) == 15
