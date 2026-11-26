"""Consultas e seleção de clientes no IXC."""

from collections import defaultdict
import json
from pathlib import Path

from ORM_IXC.context.contextModels.cliente import Cliente
from ORM_IXC.models.tableModels.clienteModel import ClientModel
from ORM_IXC.context.contextModels.contratoDoCliente import ContratoDoCliente
from ORM_IXC.models.tableModels.contratoDoClienteModel import ContratoDoClienteModel
from ORM_IXC.context.contextModels.planosPorContrato import PlanosPorContrato
from ORM_IXC.models.tableModels.planosPorContratoModel import PlanosPorContratoModel
from ORM_IXC.statemants.CRUD.select import select

from utils import formatar_documento, get_field

def _carregar_blacklist() -> set[str]:
    """Carrega CPFs/CNPJs bloqueados do JSON ao lado deste módulo."""
    caminho = Path(__file__).with_name("blacklist_cpfs.json")
    with caminho.open(encoding="utf-8") as arquivo:
        documentos = json.load(arquivo)
    if not isinstance(documentos, list) or not all(
        isinstance(documento, str) for documento in documentos
    ):
        raise ValueError(f"Formato inválido em {caminho}: esperado uma lista de strings")
    return {"".join(filter(str.isdigit, documento)) for documento in documentos}


def _valor(registro, campo):
    """Lê campo de DTO, dicionário simples ou output_dict prefixado do ORM."""
    if isinstance(registro, dict):
        if campo in registro:
            return registro[campo]
        for chave, valor in registro.items():
            if chave.endswith(f".{campo}"):
                return valor
        return None
    valor = getattr(registro, campo, None)
    return getattr(valor, "_val", valor)

def produtos_ixc(
    cliente: Cliente, 
    contrato: ContratoDoCliente,
    plano: PlanosPorContrato,
    documentos: list[str] 
    ):
    if not documentos:
        return []
    clientes =  (
        select(cliente)
        .columns(
            ClientModel.id,
            ClientModel.fantasia,
            ClientModel.cnpj_cpf,
            ClientModel.ativo,
            ContratoDoClienteModel.id,
        )
        .where(
            (ClientModel.ativo == 'S') &
            ClientModel.cnpj_cpf.In(*documentos)
        )
        .join(contrato, ClientModel.id == ContratoDoClienteModel.id_cliente)
        .join(plano, 
              PlanosPorContratoModel.id_contrato == ContratoDoClienteModel.id,
              PlanosPorContratoModel.id_produto.In(2003, 2004))
        .execute()
        )
    return clientes


def clientes_sem_produto_cftv(
    clientes_fullcam: list[dict],
    cliente: Cliente,
    contrato: ContratoDoCliente,
    plano: PlanosPorContrato,
) -> list[dict]:
    """Retorna clientes FullCam cujo CPF não possui produto CFTV no IXC.

    As consultas ao IXC são separadas. Os planos são associados tanto pelo
    contrato (id_contrato) quanto pelo plano de venda (id_vd_contrato).
    """
    por_documento_fullcam = {}
    blacklist = _carregar_blacklist()
    for item in clientes_fullcam:
        documento = formatar_documento(item.get("cnpj"))
        if documento and "".join(filter(str.isdigit, documento)) not in blacklist:
            por_documento_fullcam.setdefault(documento, []).append(item)

    if not por_documento_fullcam:
        return []

    documentos = list(por_documento_fullcam)
    clientes_ixc = (
        select(cliente)
        .columns(ClientModel.id, ClientModel.cnpj_cpf, ClientModel.ativo)
        .where((ClientModel.ativo == 'S') & ClientModel.cnpj_cpf.In(*documentos))
        .execute()
    )

    cliente_ids_por_documento = defaultdict(set)
    for registro in clientes_ixc:
        documento = formatar_documento(_valor(registro, "cnpj_cpf"))
        cliente_id = _valor(registro, "id")
        if documento and cliente_id is not None:
            cliente_ids_por_documento[documento].add(str(cliente_id))

    todos_cliente_ids = sorted({
        int(cliente_id)
        for ids in cliente_ids_por_documento.values()
        for cliente_id in ids
    })
    contratos = []
    for inicio in range(0, len(todos_cliente_ids), 500):
        lote = todos_cliente_ids[inicio:inicio + 500]
        contratos.extend(
            select(contrato)
            .columns(
                ContratoDoClienteModel.id,
                ContratoDoClienteModel.id_cliente,
                ContratoDoClienteModel.id_vd_contrato,
            )
            .where(ContratoDoClienteModel.id_cliente.In(*lote))
            .execute()
        )

    contrato_para_cliente = {}
    plano_venda_para_clientes = defaultdict(set)
    for registro in contratos:
        contrato_id = _valor(registro, "id")
        cliente_id = _valor(registro, "id_cliente")
        plano_venda_id = _valor(registro, "id_vd_contrato")
        if cliente_id is None:
            continue
        cliente_id = str(cliente_id)
        if contrato_id is not None:
            contrato_para_cliente[str(contrato_id)] = cliente_id
        if plano_venda_id is not None:
            plano_venda_para_clientes[str(plano_venda_id)].add(cliente_id)

    planos_cftv = select(plano).where(
        PlanosPorContratoModel.id_produto.In(2003, 2004)
    ).execute()
    contratos_com_cftv = {
        str(_valor(registro, "id_contrato"))
        for registro in planos_cftv
        if _valor(registro, "id_contrato") is not None
    }
    clientes_com_cftv = {
        cliente_id
        for contrato_id, cliente_id in contrato_para_cliente.items()
        if contrato_id in contratos_com_cftv
    }
    planos_venda_com_cftv = {
        str(_valor(registro, "id_vd_contrato"))
        for registro in planos_cftv
        if _valor(registro, "id_vd_contrato") is not None
    }
    for plano_venda_id in planos_venda_com_cftv:
        clientes_com_cftv.update(
            plano_venda_para_clientes.get(plano_venda_id, set())
        )

    sem_produto = []
    for documento, itens in por_documento_fullcam.items():
        ids_ixc = cliente_ids_por_documento.get(documento, set())
        tem_cftv = bool(ids_ixc & clientes_com_cftv)
        if not tem_cftv:
            sem_produto.extend(itens)
    return sem_produto


def cadastros_ixc(cliente: Cliente, documentos: list[str]):
    """Busca os cadastros do IXC cujos documentos estejam na lista."""
    print("documentos")
    print(documentos)
    if not documentos:
        return []
    return (
        select(cliente)
        .columns(
            ClientModel.id,
            ClientModel.fantasia,
            ClientModel.cnpj_cpf,
            ClientModel.ativo
        )
        .where(
            (ClientModel.ativo == 'N') &
            ClientModel.cnpj_cpf.In(*documentos)
        )
        .execute()
    )

def selecionar_inativos(clientes_fullcam, cliente_ixc):
    """Retorna elegíveis e ignorados conforme o documento e o status no IXC."""
    elegiveis, ignorados, candidatos = [], [], []

    for cliente in clientes_fullcam:
        documento = formatar_documento(cliente.get("cnpj"))
        base = {
            "id": cliente["id"],
            "nome": cliente.get("descricao"),
            "documento": documento
        }
        if documento:
            candidatos.append(base)
        else:
            ignorados.append({**base, "motivo": "documento inválido"})

    documentos = sorted({cliente["documento"] for cliente in candidatos})
    print(f"Consultando {len(documentos)} documento(s) no IXC em uma única busca...")
    registros = cadastros_ixc(cliente_ixc, documentos)
    print(f"{len(registros)} cadastro(s) retornado(s) pelo IXC")

    por_documento = defaultdict(list)
    for registro in registros:
        raw = get_field(registro.to_dict(), "cnpj_cpf")
        por_documento[formatar_documento(raw) or raw].append(registro)

    for base in candidatos:
        registros_documento = por_documento.get(base["documento"], [])
        if not registros_documento or any(
            str(get_field(registro, "ativo")).upper() == "S"
            for registro in registros_documento
        ):
            ignorados.append({**base, "motivo": "possui cadastro ativo no IXC"})
        else:
            elegiveis.append(base)

    return elegiveis, ignorados


def selecionar_produtos_cftv(clientes_fullcam, cliente_ixc, contrato, plano):
    """Retorna registros IXC de clientes FullCam que possuem plano CFTV."""
    documentos = sorted({
        formatar_documento(cliente.get("cnpj"))
        for cliente in clientes_fullcam
        if formatar_documento(cliente.get("cnpj"))
    })
    registros = produtos_ixc(
        cliente_ixc,
        contrato,
        plano,
        documentos,
    )
    por_documento = defaultdict(list)
    for registro in registros:
        dados = registro.to_dict()
        documento = formatar_documento(get_field(dados, "cnpj_cpf"))
        por_documento[documento].append(registro)

    resultado = []
    for cliente in clientes_fullcam:
        documento = formatar_documento(cliente.get("cnpj"))
        if documento:
            resultado.append({
                "cliente_fullcam": cliente,
                "produtos_ixc": por_documento.get(documento, []),
            })
    return resultado

