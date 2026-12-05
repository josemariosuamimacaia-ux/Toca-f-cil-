"""Testes básicos das páginas, formulários e fluxos principais do CotaFácil.

Executar com: python -m unittest discover -s tests -v
"""
import os
import re
import unittest

# A base SQLite em memória é apenas para os testes locais; não altera o Render.
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-only-secret-key-not-for-production"
os.environ["COOKIE_SECURE"] = "0"

from app import app, db, User, Simulation, StockItem  # noqa: E402


class CotaFacilSmokeTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=True, SESSION_COOKIE_SECURE=False)
        self.client = app.test_client()
        with app.app_context():
            db.drop_all()
            db.create_all()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def csrf_token(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200, f"GET {path} falhou")
        match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
        self.assertIsNotNone(match, f"Token CSRF não encontrado em {path}")
        return match.group(1).decode()

    def register_and_login(self):
        token = self.csrf_token("/registar")
        response = self.client.post("/registar", data={
            "csrf_token": token,
            "name": "Utilizador de Teste",
            "email": "teste@example.com",
            "password": "senha-segura-123",
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"VIS\xc3\x83O GERAL", response.data)

    def test_public_pages_and_health(self):
        for path in ("/", "/registar", "/entrar", "/robots.txt", "/sitemap.xml", "/google4a5cd989738543d6.html"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        health = self.client.get("/saude")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["database"], "ok")

    def test_register_calculate_history_stock_and_private_pages(self):
        self.register_and_login()

        for path in ("/painel", "/calculadora", "/historico", "/stock", "/mapa", "/parceiros", "/pagamentos"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

        token = self.csrf_token("/calculadora")
        response = self.client.post("/calculadora", data={
            "csrf_token": token, "product": "Produto teste", "quantity": "10",
            "purchase": "10000", "freight": "1000", "other": "500", "selling": "1500",
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        with app.app_context():
            self.assertEqual(Simulation.query.count(), 1)
            self.assertEqual(Simulation.query.first().estimated_profit_kz, 3500)

        token = self.csrf_token("/stock")
        response = self.client.post("/stock", data={
            "csrf_token": token, "product": "Produto teste", "quantity": "5", "unit_cost": "200",
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        with app.app_context():
            item = StockItem.query.first()
            self.assertIsNotNone(item)
            item_id = item.id

        token = self.csrf_token("/stock")
        response = self.client.post(f"/stock/{item_id}/eliminar", data={"csrf_token": token}, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        with app.app_context():
            self.assertEqual(StockItem.query.count(), 0)

    def test_login_logout_and_csrf_protection(self):
        self.register_and_login()
        self.client.post("/sair", data={"csrf_token": self.csrf_token("/calculadora")}, follow_redirects=True)
        token = self.csrf_token("/entrar")
        response = self.client.post("/entrar", data={
            "csrf_token": token, "email": "teste@example.com", "password": "senha-segura-123",
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.post("/sair", data={}, follow_redirects=True).status_code, 400)


if __name__ == "__main__":
    unittest.main()
