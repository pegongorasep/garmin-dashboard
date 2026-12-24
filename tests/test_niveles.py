"""The unlocking rule of the route ladder (docs/PLAN_NIVELES_RUTAS.md), pure."""
import pytest

from dashboard import niveles


def test_al_empezar_hay_dos_abiertos_en_personal_y_tres_en_grupo():
    assert niveles.abiertos([]) == {1, 2}
    assert niveles.abiertos([], grupo=True) == {1, 2, 3}


@pytest.mark.parametrize("terminados,personal,grupo", [
    ([1], {1, 2, 3}, {1, 2, 3}),
    ([2], {1, 2, 3, 4}, {1, 2, 3, 4}),
    ([3], {1, 2, 4, 5}, {1, 2, 3, 4, 5}),
    ([1, 2, 3], {1, 2, 3, 4, 5}, {1, 2, 3, 4, 5}),
    ([5], {1, 2, 6, 7}, {1, 2, 3, 6, 7}),
    ([7], {1, 2}, {1, 2, 3}),   # nothing above the last one
    ([6, 6, 6], {1, 2, 7}, {1, 2, 3, 7}),   # repeating does not open more
])
def test_terminar_el_nivel_n_abre_n_mas_1_y_n_mas_2(terminados, personal, grupo):
    assert niveles.abiertos(terminados) == personal
    assert niveles.abiertos(terminados, grupo=True) == grupo


def test_el_nivel_que_hay_que_terminar_para_abrir_otro():
    assert niveles.para_abrir(3, {1, 2}) == 1
    assert niveles.para_abrir(4, {1, 2}) == 2
    assert niveles.para_abrir(5, {1, 2}) == 3   # none of 3 and 4 is open: still the true one, two levels below
    assert niveles.para_abrir(5, {1, 2, 3}) == 3
    assert niveles.para_abrir(7, {1, 2, 3, 4}) == 5
    assert niveles.para_abrir(6, {1, 2}) == 4
