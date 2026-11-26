"""Ponto de entrada para a limpeza de clientes inativos no FullCam."""

import json
from datetime import datetime

from dotenv import load_dotenv

from ORM_IXC.context.contextModels.cliente import Cliente
from ORM_IXC.context.contextModels.contratoDoCliente import ContratoDoCliente
from ORM_IXC.context.contextModels.planosPorContrato import PlanosPorContrato
from ORM_IXC.context.request.manager import Manager

from full_cam import FullCamClient
from ixc import clientes_sem_produto_cftv
from utils import require_env, trow

APPLY = True # False executa apenas a simulação; True aplica as exclusões.
MAX_CLIENTES = None  # Ex.: 5 para limitar a execução; None processa todos.

load_dotenv()

def remover_cliente(fc: FullCamClient, cliente: dict, log):
    """Apaga câmeras do cliente e depois o próprio cliente."""
    cliente_id = cliente["id"]
    fc.trocar_conta(cliente_id)
    try:
        cameras = (
            cam 
            if (cam := fc.listar_cameras()) is not None 
            else trow("Lista de câmeras vazia")
        )
        for camera in cameras["data"]:
            fc.excluir_camera(camera["id"])
            print(f"Câmera excluída: {camera}")
            log({
                "evento": "camera_excluida",
                "cliente": cliente_id,
                "camera": camera,
            })
        fc.retornar_conta()
        fc.reculperar_cameras(cliente_id, cameras["total"])
        restantes = cameras["total"]
        if restantes:
            raise RuntimeError(f"{restantes} câmera(s) ainda existem; cliente preservado")
    except:
        print(f"ERRO CRÍTICO: não foi possível voltar à matriz ({error}). Abortando.")
        raise SystemExit(2)

    if cliente.get("apagar_login"):
        fc.excluir_cliente(cliente_id)
        log({"evento": "login_excluido", "cliente": cliente})
    else:
        fc.excluir_cliente(cliente_id)
        log({"evento": "cliente_excluido", "cliente": cliente})


def main():
    fc = FullCamClient()
    manager = Manager(require_env("IXC_HOST"), require_env("IXC_TOKEN"))
    cliente_ixc = Cliente(manager)
    contrato_ixc = ContratoDoCliente(manager)
    plano_ixc = PlanosPorContrato(manager)

    clientes = fc.listar_clientes()
    print(f"{len(clientes)} clientes no FullCam\n")

    elegiveis = clientes_sem_produto_cftv(
        clientes,
        cliente_ixc,
        contrato_ixc,
        plano_ixc,
    )
    if MAX_CLIENTES:
        elegiveis = elegiveis[:MAX_CLIENTES]

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"\nClientes FullCam sem produto CFTV no IXC: {len(elegiveis)}")
    
    for cliente in elegiveis:
        extra = (
            f" | câmeras: {fc.contar_cameras_cliente(cliente['id'])}"
            if not APPLY
            else ""
        )
        print(
            f"  - {cliente['id']}  {cliente.get('cnpj')}  "
            f"{cliente.get('descricao')}{extra}"
        )

    if not APPLY:
        print("\nSimulação: nada foi apagado. Mude APPLY para True para executar.")
        return
    if not elegiveis:
        return

    log_path = f"logs/removidos_{stamp}.jsonl"
    
    with open(log_path, "a", encoding="utf-8") as log_file:
        def log(entry):
            entry["quando"] = datetime.now().isoformat()
            log_file.write(json.dumps(entry, ensure_ascii=False) + "\n")
            log_file.flush()

        ok, falhas = 0, []
        for cliente in elegiveis:
            try:
                remover_cliente(fc, cliente, log)
                ok += 1
                print(f"OK    {cliente['id']} {cliente.get('descricao')}")
            except SystemExit:
                raise
            except Exception as error:
                falhas.append(cliente["id"])
                log({"evento": "falha", "cliente": cliente, "erro": str(error)})
                print(f"FALHA {cliente['id']} {cliente.get('descricao')}: {error}")

    print(f"\nConcluído: {ok} excluídos, {len(falhas)} falhas. Log: {log_path}")


if __name__ == "__main__":
    main()

