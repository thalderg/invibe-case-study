import pytest

from app.money import calcola_rate, format_eur, to_cent


def test_to_cent():
    assert to_cent("350.00") == 35000
    assert to_cent("100") == 10000
    assert to_cent("0.01") == 1


def test_to_cent_rifiuta_terzo_decimale():
    with pytest.raises(ValueError):
        to_cent("10.005")


def test_format_eur():
    assert format_eur(35000) == "350,00 €"
    assert format_eur(3001) == "30,01 €"
    assert format_eur(0) == "0,00 €"


def test_rate_mario_e_giulia():
    # Valori attesi dal documento dell'assessment
    assert calcola_rate(45000, [40, 30, 30]) == [18000, 13500, 13500]
    assert calcola_rate(35000, [40, 30, 30]) == [14000, 10500, 10500]


def test_terza_rata_assorbe_il_centesimo():
    # 100,01 EUR: 40% = 40,004 -> 40,00 ; 30% = 30,003 -> 30,00 ; terza = 30,01
    assert calcola_rate(10001, [40, 30, 30]) == [4000, 3000, 3001]


def test_somma_rate_sempre_uguale_alla_quota():
    for quota in range(0, 100_001, 7):
        assert sum(calcola_rate(quota, [40, 30, 30])) == quota


def test_percentuali_che_non_sommano_100():
    with pytest.raises(ValueError):
        calcola_rate(10000, [40, 30, 20])
