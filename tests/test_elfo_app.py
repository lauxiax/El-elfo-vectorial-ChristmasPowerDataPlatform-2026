import unittest

from web import elfo_app


class ElfoAppTests(unittest.TestCase):
    def setUp(self):
        self.historial_original = list(elfo_app.HISTORIAL)
        elfo_app.HISTORIAL.clear()

    def tearDown(self):
        elfo_app.HISTORIAL[:] = self.historial_original

    def test_precio_maximo_acepta_coma_decimal_y_moneda(self):
        self.assertEqual(elfo_app.precio_maximo("hasta 19,95 euros"), 19.95)

    def test_texto_acumulado_limita_turnos_y_anade_el_deseo_actual(self):
        elfo_app.HISTORIAL.extend(
            {"deseo": f"deseo {numero}"} for numero in range(4)
        )

        texto = elfo_app.texto_acumulado("deseo actual")

        self.assertEqual(texto, "deseo 1 . deseo 2 . deseo 3 . deseo actual")

    def test_mensajes_llm_incluye_historial_y_deseo_actual(self):
        elfo_app.HISTORIAL.append(
            {"deseo": "un regalo calentito", "contexto": "Bufanda", "respuesta": "¡Una bufanda!"}
        )

        mensajes = elfo_app.mensajes_llm("para mi abuela", "Manta")

        self.assertEqual(mensajes[0]["role"], "system")
        self.assertIn("un regalo calentito", mensajes[1]["content"])
        self.assertEqual(mensajes[2]["content"], "¡Una bufanda!")
        self.assertIn("para mi abuela", mensajes[3]["content"])
        self.assertIn("Manta", mensajes[3]["content"])


if __name__ == "__main__":
    unittest.main()
