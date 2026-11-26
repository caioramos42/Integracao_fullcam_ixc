# Limpeza de clientes FullCam e validação no IXC

Este diretório contém o fluxo que compara os documentos de clientes cadastrados
no FullCam com cadastros e produtos no IXC.

## Critério do relatório

A função `clientes_sem_produto_cftv`, em `ixc.py`, retorna os clientes presentes
no FullCam que não têm produto CFTV correspondente no IXC. O produto é
identificado pelos códigos `id_produto` 2003 e 2004. A associação considera
tanto `id_contrato` quanto `id_vd_contrato`. CPFs/CNPJs sem cadastro no IXC
também entram no resultado. Os documentos são cruzados após normalização dos
dígitos.

## Blacklist

Os documentos que devem ser ignorados ficam em `blacklist_cpfs.json`, como uma
lista JSON de strings. A aplicação carrega esse arquivo ao executar a função de
seleção. A pontuação é removida antes da comparação, então os documentos podem
ser escritos com ou sem máscara.

## Gerar relatório de CPFs

Execute `python test_temporario.py` a partir deste diretório (com as variáveis
de ambiente do FullCam e IXC configuradas). O script consulta as APIs e grava
`clientes_sem_plano_cftv.csv`, sem excluir clientes.

## Limpeza pelo fluxo principal

`final.py` usa a mesma função para montar a lista de clientes elegíveis. Confira
a constante `APPLY` em `final.py` antes de executar: `False` apenas simula; `True`
executa as exclusões no FullCam.
