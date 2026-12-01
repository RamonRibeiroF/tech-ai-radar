# Rubrica de notícias — tech-ai-radar

**Versão:** v1.0 · **Data:** 2026-12-01

Esta rubrica define **categoria** e **relevância** de cada notícia. Ela vale
igualmente para o rótulo manual (gabarito, Fase 3) e para o prompt do LLM
(Fase 4), para que os dois meçam a mesma coisa.

Os exemplos são notícias reais coletadas em 26/11–01/12/2026 (título e link;
o texto fica no site do veículo).

## Regras gerais

1. **Julgue só pelo título e pelo trecho do RSS.** É a mesma informação que o
   LLM e o baseline recebem. Não abra a matéria para decidir.
2. **Uma categoria por notícia.** Se mais de uma servir, use a **ordem de
   prioridade** da tabela abaixo (a primeira que se aplica vence).
3. **Na dúvida entre duas notas, escolha a menor** e explique na coluna
   `observacao`.
4. **Conteúdo patrocinado** ("branded content", "publieditorial") recebe no
   máximo nota 2, qualquer que seja o tema.
5. **Destaque = nota 4 ou 5.** É o que aparece no topo do radar e o que a
   avaliação mede como "acertou o que importa".

## Categorias (lista fechada)

Ordem = prioridade de desempate.

| # | Código | Categoria | O que entra | Exemplo real |
|---|---|---|---|---|
| 1 | `negocios_mercado` | Negócios e mercado | Investimentos, aquisições, resultados, executivos, estudos de mercado, casos de adoção corporativa | [Visa conclui aquisição da BioCatch por US$ 2,4 bilhões](https://www.mobiletime.com.br/noticias/01/12/2026/visa-compra-biocatch-fim/) |
| 2 | `dados_analytics` | Dados e analytics | Plataformas de dados, BI, engenharia e governança de dados, casos em que a novidade é a análise de dados | [Accor usa IA para analisar 1,5 milhão de avaliações de hóspedes](https://tiinside.com.br/30/11/2026/accor-usa-ia-para-analisar-15-milhao-de-avaliacoes-de-hospedes/) |
| 3 | `ferramentas_programacao` | Ferramentas e programação | Ferramentas para quem desenvolve ou analisa: linguagens, IDEs, frameworks, protocolos (MCP), open source, uso de IA para programar | [O que é MCP? Saiba para que serve o padrão de inteligência artificial](https://tecnoblog.net/responde/o-que-e-mcp-saiba-para-que-serve-o-padrao-de-inteligencia-artificial/) |
| 4 | `regulacao_politicas` | Regulação e políticas | Leis, projetos de lei, reguladores (ANPD, Cade, Anatel), decisões de governo e tribunais sobre tecnologia, dados ou IA | [Projeto de lei quer dar mais poder ao Cade para punir big techs](https://tecnoblog.net/noticias/projeto-de-lei-quer-dar-mais-poder-ao-cade-para-punir-big-techs/) |
| 5 | `seguranca_privacidade` | Segurança e privacidade | Ataques, vazamentos, vulnerabilidades, golpes, proteção de dados pessoais, conformidade com LGPD | [MedSênior sofre ataque cibernético e dados de saúde de clientes foram vazados](https://convergenciadigital.com.br/mercado/medsenior-sofre-ataque-cibernetico-e-dados-de-saude-de-clientes-foram-vazados/) |
| 6 | `ia_produtos` | Lançamentos de modelos e produtos de IA | Novos modelos, recursos de IA em produtos, estratégia das empresas de IA (OpenAI, Anthropic, Google, Meta etc.) | [Amazon lança Ergo, sua primeira IA de pesos abertos e chips próprios](https://olhardigital.com.br/2026/12/01/inteligencia-artificial/amazon-lanca-ergo-sua-primeira-ia-de-pesos-abertos-e-chips-proprios/) |
| 7 | `pesquisa` | Pesquisa | Resultados de pesquisa científica ou de laboratório, papers, protótipos experimentais | [Anthropic encontra possível fraqueza em criptografia pós-quântica](https://tecnoblog.net/noticias/anthropic-encontra-possivel-fraqueza-em-criptografia-pos-quantica/) |
| 8 | `hardware_infraestrutura` | Hardware e infraestrutura | Chips, servidores, data centers, nuvem, redes de telecom, satélites | [Nvidia apresenta servidor de IA para satélites da SpaceX](https://tecnoblog.net/noticias/nvidia-apresenta-servidor-de-ia-para-satelites-da-spacex/) |
| 9 | `consumo_ofertas` | Dispositivos, consumo e ofertas | Celulares, gadgets, apps de consumo, promoções, guias de compra | [Cyber Monday: Galaxy S25 segue com grande desconto em oferta na Amazon](https://tecnoblog.net/achados/cyber-monday-galaxy-s25-segue-com-grande-desconto-em-oferta-na-amazon/) |
| 10 | `outros` | Outros | Entretenimento, games, séries, carros, ciência fora de tecnologia, curiosidades | [Série de Harry Potter terá 25 dias de novidades até a estreia no Natal](https://canaltech.com.br/entretenimento/serie-de-harry-potter-tera-25-dias-de-novidades-ate-a-estreia-no-natal/) |

**Casos de fronteira:**

- Investimento, aquisição ou IPO de empresa de IA → `negocios_mercado`
  (prioridade 1 vence 6).
- Vazamento causado por IA → `seguranca_privacidade` (prioridade 5 vence 6).
- Lei sobre IA → `regulacao_politicas` (prioridade 4 vence 6).
- Empresa adota IA e o foco é o resultado de negócio (custo, tempo,
  receita) → `negocios_mercado`; se o foco é *como* os dados foram
  analisados → `dados_analytics`.
- Lançamento de celular com recurso de IA → `consumo_ofertas`, salvo se a
  notícia for sobre o modelo de IA em si.

## Relevância (1 a 5)

**Para quem:** analista de dados em consultoria de estratégia, interessado em
IA, ferramentas e dados. A pergunta é: *"eu perderia algo importante se não
lesse esta notícia hoje?"*

Notícias de governo digital e setor público seguem a mesma escala, sem
pontos extras: valem pelo que dizem sobre dados, IA e ferramentas.

| Nota | Significado | Exemplos reais |
|---|---|---|
| **5** | **Muda o que eu faço ou recomendo agora.** Ferramenta, modelo ou regra que posso usar ou que afeta meu trabalho com dados e IA já. | [IBM lança IA gratuita para converter PDFs em documentos editáveis](https://tecnoblog.net/noticias/ibm-lanca-ia-gratuita-para-converter-pdfs-em-documentos-editaveis/) |
| **4** | **Importante para acompanhar IA e dados.** Movimentos relevantes das empresas de IA, mudanças no mercado de ferramentas, impacto provável em meses. | [Anthropic adia treinamento de próximo modelo de IA por segurança](https://tecnoblog.net/noticias/anthropic-adia-treinamento-de-proximo-modelo-de-ia-por-seguranca/) · [Desenvolvedores gastam mais com Gemini do que com Claude pela primeira vez](https://tecnoblog.net/noticias/desenvolvedores-gastam-mais-com-gemini-do-que-com-claude-pela-primeira-vez/) |
| **3** | **Contexto útil.** Casos de adoção com números, estudos de mercado, regulação em debate, investimentos em IA. | [Agentes de IA reduzem em até 70% tempo de processamento logístico na DHL](https://tiinside.com.br/30/11/2026/agentes-de-ia-reduzem-em-ate-70-tempo-de-processamento-logistico-na-dhl/) · [Gartner: IA vai empregar mais do que demitir até 2030](https://convergenciadigital.com.br/inovacao/gartner-ia-vai-empregar-mais-do-que-demitir-ate-2030/) |
| **2** | **Tecnologia em geral, pouco ligada a dados e IA.** Telecom, lançamentos de aparelhos, recursos de apps, troca de executivos, patrocinados. | [Vivo libera chamada via 5G no Brasil](https://tecnoblog.net/noticias/vivo-libera-chamada-via-5g-no-brasil/) · [Dreibi, ex-Cisco, assume Tenable no Brasil](https://www.baguete.com.br/noticias/dreibi-ex-cisco-assume-tenable-no-brasil) |
| **1** | **Irrelevante para mim.** Ofertas, guias de compra, games, entretenimento, carros. | [Cyber Monday: Galaxy S25 segue com grande desconto em oferta na Amazon](https://tecnoblog.net/achados/cyber-monday-galaxy-s25-segue-com-grande-desconto-em-oferta-na-amazon/) |

## Como isto vira dado

| Campo | Valores |
|---|---|
| `categoria_ramon` | um dos 10 códigos acima |
| `relevancia_ramon` | inteiro de 1 a 5 |
| `observacao` | livre; obrigatório quando houver dúvida |

## Histórico de versões

| Versão | Data | Mudança |
|---|---|---|
| v0.1 | 2026-12-01 | Rascunho inicial a partir de 188 notícias reais |
| v0.2 | 2026-12-01 | Prioridade de desempate revista pelo Ramon: negócios, dados e ferramentas primeiro |
| v1.0 | 2026-12-01 | Aprovada: notas dos exemplos confirmadas; setor público sem pontos extras |
