"""Cliente HTTP para a API do FullCam."""

from datetime import datetime

import requests

#from decorators.logable import logable
from utils import require_env


class FullCamClient:
    """Controla contas, clientes e câmeras no FullCam."""

    def __init__(self):
        self.base_url = require_env("FULL_CAM_HOST")
        self.session = requests.Session()
        self._login(
            require_env("FULL_CAM_LOGIN"),
            require_env("FULL_CAM_PASSWORD")
        )

    def _login(self, email: str, password: str):
        response = self.session.post(
            f"{self.base_url}/login",
            data={
                    "username": email,
                    "password": password
                  },
        )
        response.raise_for_status()
        self.session.headers.update(
            {
                "Authorization": response.json()["token"],
                "Accept": "application/json"
            }
        )

    def _request(self, method: str, endpoint: str, **kwargs):
        response = self.session.request(
            method,
            f"{self.base_url}{endpoint}",
            **kwargs
        )
        
        response.raise_for_status()
        return response.json() if response.content else None

    def listar_clientes(self, limit: int = 5000):
        response = self._request(
            "GET",
            "/api/v1/empresa/camada",
            params={"keyword": "", "limit": limit, "offset": 0},
        )
        if response["total"] > len(response["data"]):
            raise RuntimeError(
                f"Lista truncada: total={response['total']} recebidos={len(response['data'])}"
            )
        return response["data"]

    def excluir_cliente(self, id_cliente: int):
        return self._request(
            "DELETE",
            f"/api/v1/empresa/client/{id_cliente}"
        )

    def trocar_conta(self, id_empresa: int):
        return self._request(
            "PUT",
            "/api/v1/usuario/empresa/trocar",
            data={
                "id_empresa": id_empresa
            }
        )

    def retornar_conta(self):
        return self._request(
            "PUT",
            "/api/v1/usuario/empresa/retornar/matriz"
        )

    def listar_cameras(self, limit: int = 5000):
        response = self._request(
            "GET",
            "/api/v1/camera/cameras",
            params = {
                "filter": "enabled",
                "keyword": "",
                "limit": limit,
                "offset": 0
            },
        )
        if response["total"] > len(response["data"]):
            raise RuntimeError(
                f"Lista de câmeras truncada: total={response['total']} recebidas={len(response['data'])}"
            )
        return response

    def excluir_camera(self, id_camera: int):
        return self._request(
            "DELETE",
            f"/api/v1/camera/{id_camera}/excluir"
        )
        
    #@logable("camera_excluida cliente: {id_cliente}, camera: {id_camera}")
    def excluir_cameras(self, cameras: list):
        return [self.excluir_camera(c.get('id')) for c in cameras]

    def contar_cameras_cliente(self, id_cliente: int):
        try:
            response = self._request(
                "GET",
                f"/api/v1/empresa/camada/{id_cliente}/cameras"
            )
            if isinstance(response, dict):
                return response.get(
                    "total",
                    len(response.get("data", []))
                )
            return len(response or [])
        except Exception:
            return "?"

    def reculperar_cameras(self, id_cliente: int, quantidade: int):
        """Devolve à matriz as licenças liberadas ao remover as câmeras.

        A API responde com HTTP 204 quando a operação é concluída, portanto
        `_request` retorna `None` nesse caso.
        """
        if quantidade < 0:
            raise ValueError("quantidade não pode ser negativa")
        if quantidade == 0:
            return None
        return self._request(
            "PATCH",
            "/api/v1/acessos/change/resgatar",
            data={
                "plano": 1,
                "camada": id_cliente,
                "quantidade": quantidade,
            },
        )
