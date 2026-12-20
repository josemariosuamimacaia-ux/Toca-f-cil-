# Mapa Comercial de Angola — CotaFácil

## O que foi implementado
- Página pública `/mapa`, acessível sem iniciar sessão.
- Mapa interativo das 21 províncias, com seleção de província e ficha comercial lateral.
- Ficha pública apresenta clientes registados, produtos vendidos, produtos com pouca oferta/em falta e quantidade de cancelamentos registados.
- Endpoint público `/api/mapa-angola` fornece apenas agregados e listas comerciais; não expõe nomes, emails ou contactos de clientes.
- Na área do dono (`/dono`) existe a secção “Mapa comercial · gestão das províncias” para editar o número de clientes e as listas de produtos em cada uma das 21 províncias.
- Na mesma área existe a tabela de cancelamentos, com criação, edição e eliminação de registos. O total por província alimenta o mapa público.
- Os novos dados são guardados em tabelas próprias da base de dados (`dados_provincia` e `cancelamento_provincia`). O `db.create_all()` da aplicação cria estas tabelas quando o serviço inicia, sem apagar as tabelas existentes.

## Fontes e limites cartográficos
- A divisão em 21 províncias segue a Lei n.º 14/24, de 5 de Setembro de 2024, publicada no Diário da República.
- A geometria do mapa é carregada de `https://raw.githubusercontent.com/sam190890/AGL-_DPA2025_SM/main/Angola_Provincias_v2.geojson`.
- A fonte declara que a geometria foi vetorizada com apoio de IA a partir dos mapas anexos à lei e pode conter desvios. Serve para visualização e exploração comercial geral; não deve ser usada como levantamento topográfico, cadastral ou prova de limites legais.
- A página precisa de internet para carregar Leaflet e o GeoJSON. Se a ligação externa falhar, a página apresenta uma mensagem de erro em vez de inventar o mapa.
- A base de dados comercial começa vazia. Os números e produtos só aparecem depois de serem introduzidos pelo dono; não foram criados clientes, vendas ou faltas fictícias.

## Testes realizados
- Sintaxe Python verificada com `py_compile` e `ast.parse`.
- Templates Jinja (`map.html`, `dono.html` e `base.html`) compilados com os filtros da aplicação registados.
- Não foi possível executar teste Flask completo neste ambiente porque as dependências Flask não estão instaladas aqui. O ZIP deve ser publicado e testado no ambiente Render antes de ser considerado operacional em produção.
