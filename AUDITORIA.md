# Relatório de auditoria técnica · Textfox Waterfox

## 1. Identificação

15 de dezembro de 2026 · [834031b](https://github.com/aflbos/textfox/commit/834031b65a6cc75e12b07156b4a132762d32c474) · codex/phase-6-validation · 1.0.0-waterfox.3. A main permanece em 51c477f. A comparação desde 8398078 inclui 28 arquivos alterados, 1.401 inserções e 255 remoções, inclusive os comandos de desvinculação de abas.

Tema Gecko para uso pessoal, com CSS, SVG, JavaScript privilegiado opcional, Sine, Bash, PowerShell, Nix e ferramentas Python e Node. Inventário de 281 arquivos rastreados. Contagem física de fontes e automação, sem SVG, dados JSON, documentação, ferramentas auxiliares firefox-chrome ou artefatos gerados.

|Grupo|Arquivos|Linhas|
|---|---:|---:|
|Produto e ferramentas de distribuição|37|5.947|
|Testes|30|6.349|
|Automação e configuração YAML em .github|5|322|
|Total|72|12.618|

A revisão combinou inventário, análise estática dirigida por risco em todas as camadas, provas em perfis descartáveis e reprocessamento dos artefatos do mesmo SHA. Não houve leitura manual linha por linha de todos os arquivos, revisão artística de cada ícone, pentest, busca externa de vulnerabilidades ou nova execução dos navegadores. Nenhum arquivo do projeto foi alterado.

## 2. Resumo executivo

**9,169 → 9,2/10 · Excelente · Pronto para produção com ressalvas.** A evolução é de +1,740 desde a auditoria inicial e +0,107 desde a Fase 15. O maior ganho recente está na resposta das árvores e na validação nativa de contraste. O risco mais imediato está na distância entre o que o pacote promete e o que os instaladores efetivamente aceitam.

Os cenários originais de Q01 a Q04 foram tratados. O resumo SHA-256 fixa os nomes obrigatórios, o instalador Bash verifica as preferências pedidas, o Sine compara os controles e o CSS e a CI exige identidade do relatório. Q05 ganhou evidência nativa e Q06 ganhou comparação controlada. Há limites adicionais descritos abaixo. Nenhum achado demonstra corrupção no ZIP atual.

### Evidência desta rodada

- 46 arquivos verificados sintaticamente, Node 35/35, Python 16/16. Bash 18/18, PowerShell 7 e Windows PowerShell 5.1 com 21/21 cada, pacote CSS do Nix aprovado. O Windows PowerShell exigiu permissão de execução limitada ao processo de teste. Os testes de instalação simulam interrupção e conflito deliberados.
- 187/187 SVG com raiz válida, 30 variáveis em defaults.css e 18 controles vinculados. O ZIP de 233 entradas passou no teste de integridade e na reconstrução com --verify. SHA-256 c87cfef467b7d7a53f9fd1abe25f5af7e25550550d2856d92e605251faebedf9.
- Os três resumos reproduziram os resultados dos 27 JSON. Oito casos negativos anteriores continuaram rejeitados. Destino de publicação ocupado permaneceu intacto. As nove rodadas reais passaram em duas verificações extras de coerência dos tempos e ordenação.
- Os resultados do mesmo commit [Waterfox](https://github.com/aflbos/textfox/actions/runs/49599545016), [Sine e NVDA](https://github.com/aflbos/textfox/actions/runs/49599545022), [instalador](https://github.com/aflbos/textfox/actions/runs/49599545077) e [Nix](https://github.com/aflbos/textfox/actions/runs/49599545021) foram aproveitados da Fase 19. A suíte local completa registrada foi 67/67. As contagens de suítes sobrepostas não foram somadas como cobertura única.
- [Execução que produziu as medições da Fase 19](https://github.com/aflbos/textfox/actions/runs/49599545016). O relatório detalhado e o pacote de 59 itens foram entregues separadamente.

## 3. Placar comparativo

|Dimensão|Peso|Inicial|F4|F7|Parecer F11|Auditoria F11|F15|F19|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Arquitetura e design|13%|8,0|8,6|8,8|9,1|9,1|9,2|9,2|
|Qualidade e legibilidade|10%|7,7|8,3|8,6|9,0|9,0|9,0|9,1|
|Correção e confiabilidade|13%|6,7|8,1|8,6|9,2|8,6|8,9|9,1|
|Segurança|12%|7,3|8,2|8,6|8,8|8,8|8,8|8,9|
|Performance|7%|7,6|8,3|8,5|8,8|8,8|8,9|9,2|
|Persistência|5%|7,4|8,2|8,5|9,1|8,8|9,1|9,2|
|Testes e qualidade|10%|8,1|8,7|9,2|9,6|9,2|9,5|9,6|
|Manutenibilidade|8%|7,1|8,2|8,6|9,1|9,0|9,2|9,2|
|Escalabilidade e resiliência|5%|7,1|7,9|8,4|8,8|8,8|8,9|9,1|
|Dependências|3%|7,3|8,4|8,6|8,7|8,7|8,7|8,7|
|DevOps e infraestrutura|4%|7,5|8,5|9,1|9,5|9,2|9,5|9,5|
|Observabilidade|2%|6,9|7,6|8,0|8,5|8,3|8,8|8,9|
|Documentação e experiência Dev|3%|7,8|8,4|9,0|9,2|9,1|9,3|9,3|
|Frontend e experiência do usuário|3%|6,8|8,3|8,3|8,8|8,8|9,0|9,3|
|APIs e integrações|2%|7,1|8,1|8,6|9,0|8,8|8,9|9,0|
|Ponderada|100%|7,429|8,304|8,675|9,065|8,901|9,062|9,169|

Soma dos produtos na F19 de 916,9 dividida por 100. Cobertura das dimensões aplicáveis de 100%. Persistência considera arquivos de perfil, preferências e recuperação. APIs incluem Gecko e Sine. Não há serviço web, autenticação de servidor ou banco relacional a pontuar. A primeira nota da F11 era um parecer anterior à reauditoria. As comparações usam as notas históricas publicadas e não reaplicam os novos casos retroativamente.

## 4. Visão arquitetural

O navegador importa defaults.css antes das personalizações. userContent.css separa o escopo de conteúdo das regras pessoais para a interface. O Sine registra os scripts para browser.xhtml e as preferências selecionam regras CSS. O serviço do Waterfox controla o parentesco e a ordem física das abas exige sincronização. O script de favoritos acompanha o Places e descarta resultados atrasados.

O Bash prepara arquivos e salva o estado anterior. O PowerShell prepara o pacote, verifica mods.json e usa um diário de recuperação. Home Manager combina configurações e entradas. O wrapper Nix junta folhas e instala o par por AutoConfig com reservas, digest e reversão protegida. A distribuição usa blobs do Git e metadados fixos. O limite de confiança é o código carregado no perfil do usuário.

## 5. Pontos fortes

- nix/pkgs/install-profile.js, linhas 66–207, protege conteúdo editado inclusive ao reverter uma publicação parcial.
- chrome/tab-move-menu.uc.js, linhas 220–321, restringe o recálculo ao ramo conhecido e conserva o caminho completo para mudanças estruturais. tests/waterfox-layout.py compara o resultado com o recálculo integral.
- chrome/tab-move-menu.uc.js, linhas 429–462, e chrome/tab-drop-position.uc.js, linhas 510–540, mantêm a subárvore nos movimentos. tests/waterfox/trees.py cobre seis variantes, inclusive cancelamento.
- tools/release.py, linhas 139–192, usa o commit, fixa a representação ZIP e prepara a publicação em diretório separado.
- A captura de fala e a amostragem de cores em tests/windows-accessibility.py, linhas 85–163, permitem distinguir estado semântico e pintura.

## 6. Quantificação

|Momento|Crítica|Alta|Média|Baixa|Informativa|Total|
|---|---:|---:|---:|---:|---:|---:|
|Inicial|0|1|8|6|1|16|
|F4|0|0|4|4|2|10|
|F7|0|0|2|2|2|6|
|Parecer F11|0|0|0|0|2|2|
|Auditoria F11|0|0|2|2|2|6|
|F15|0|0|1|3|2|6|
|F19|0|0|1|3|2|6|
|F19 em %|0|0|16,7|50,0|33,3|100|

Três achados de distribuição e instalação, um de qualidade dos dados, um de acessibilidade e um de capacidade. Por módulo principal há um compartilhado por ambos os instaladores, um específico do Bash, um do empacotador, um do leitor de resultados, um de CI Windows e um de memória. Casos diferentes com a mesma causa contam uma vez.

## 7. Análise por dimensão

|Dimensão|Nota|Fundamento, limite e próximo passo|
|---|---:|---|
|Arquitetura e design|9,2|Responsabilidades de tema, comportamento e entrega separadas. Compartilhar os contratos ainda divergentes de distribuição antes de criar novas abstrações.|
|Qualidade e legibilidade|9,1|Funções de preparação e publicação distinguíveis e protocolo versionado. Reduzir a mistura de menus, cor e pintura no script de abas quando essas responsabilidades mudarem.|
|Correção e confiabilidade|9,1|Backups e recuperação testados. Fechar os casos de arquivos adicionais e de preferências inativas.|
|Segurança|8,9|Escopo da janela, origem das ações fixada e downloads conferidos. Para superar 9, limitar também o material efetivamente copiado ao perfil e provar a preservação das exceções pessoais.|
|Performance|9,2|Três pares Linux mostram ganhos nas guias. Medir a cauda de layout em outras máquinas antes de novas otimizações.|
|Persistência|9,2|Preservação de arquivos e marcadores específicos de recuperação. Cobrir também conteúdo local adicional e interrupções nos novos casos.|
|Testes e qualidade|9,6|Testes negativos, Gecko, NVDA e paridade de layout. Adicionar os contraexemplos desta auditoria. Não há porcentagem de linhas inferida.|
|Manutenibilidade|9,2|Geração de inventário e protocolo compartilhados reduzem repetição. Unificar os exemplos válidos e inválidos entre linguagens.|
|Escalabilidade e resiliência|9,1|500 abas, profundidade 11 e ciclos longos são provas relevantes. A memória residente varia e ainda falta referência longa pareada.|
|Dependências|8,7|Flake e downloads fixados. Para superar 9, exercitar periodicamente a próxima versão suportada e retirada de APIs privadas.|
|DevOps e infraestrutura|9,5|Build determinístico e matriz multiplataforma. Vincular evidência nativa ao SHA publicado, mesmo fora da branch de validação.|
|Observabilidade|8,9|Resumo reproduzível, dimensões e identidade claras. Para superar 9, rejeitar inconsistências entre tempos e explicar o campo em erro.|
|Documentação e experiência Dev|9,3|MAINTENANCE.md explica estados, compatibilidade e metodologia. Registrar a distinção entre validação do ZIP, origem e instalação.|
|Frontend e experiência do usuário|9,3|Canvas e CanvasText corrigem alto contraste. Validar alcance manual e espaço a 200% em janela estreita.|
|APIs e integrações|9,0|Detecção de capacidades e testes de arraste e restauração. APIs privadas continuam sensíveis à versão, manter testes de degradação.|

## 8. Catálogo de problemas

Os IDs S01–S06 são novos. As linhas referem-se a 834031b. Os ensaios de falha foram realizados em memória ou em diretórios temporários com o ZIP extraído.

### S01 · Arquivos fora do inventário chegam ao perfil

**Distribuição e confiabilidade · média · confirmado · prioridade 1 · M.** [Bash, linhas 276–310](https://github.com/aflbos/textfox/blob/834031b/tools/profile-installer.sh#L276-L310) e [Sine, linhas 329–338](https://github.com/aflbos/textfox/blob/834031b/tools/install-sine.ps1#L329-L338).

Ambos copiam a árvore recursivamente. A validação percorre a lista de obrigatórios e confere seu digest. Acrescentei apenas um notes.txt ao chrome de origem e o arquivo chegou ao perfil nos dois canais. O problema é a divergência entre os arquivos declarados e os transportados. Uma cópia de trabalho com arquivos esquecidos pode levá-los ao perfil e aos backups. Não houve prova de execução automática, perda de dados ou arquivo extra no ZIP oficial.

Copiar somente entradas autorizadas e tratar arquivos de configuração e marcadores internos em etapas explícitas. Testar instalação, atualização e reversão com um extra na origem. O extra deve ficar fora do destino ou provocar recusa antes da publicação. Um arquivo pessoal preexistente deve continuar preservado conforme a política do canal.

### S02 · Preferências comentadas passam na validação Bash

**Correção funcional · baixa · confirmado · prioridade 2 · S.** [prepare_preferences, linhas 330–351](https://github.com/aflbos/textfox/blob/834031b/tools/profile-installer.sh#L330-L351).

Envolvi o user.js distribuído inteiro em um comentário de bloco, mantendo cada chamada em sua linha. Com perfil vazio e resposta afirmativa o instalador saiu com código 0 e publicou o arquivo. O awk reconhece as linhas sem acompanhar o estado do comentário. As preferências podem ficar inativas apesar do sucesso. Não testei a abertura dessa cópia no Gecko.

Para o formato controlado do projeto, rejeitar blocos não suportados ou validar apenas declarações ativas. Testar bloco completo, bloco parcial, arquivo normal, arquivo pessoal já presente e recusa da instalação opcional. O perfil ativo deve ficar intacto em caso de erro.

### S03 · O contrato do ZIP é menos rigoroso que os instaladores

**Distribuição · baixa · confirmado · prioridade 3 · M.** [distribution_contract, linhas 95–111](https://github.com/aflbos/textfox/blob/834031b/tools/release.py#L95-L111), [Sine, linhas 93–164](https://github.com/aflbos/textfox/blob/834031b/tools/install-sine.ps1#L93-L164) e linhas 405–415.

Em chamadas separadas, o contrato aceitou preferences.json igual a [], user.js contendo só comentário e theme.json com id vazio. A função verifica presença e tamanho, referências, inventário, scripts e pontos de entrada. Faltam regras semânticas aplicadas posteriormente. Uma reconstrução idêntica pode repetir um erro de origem. Outros testes da CI podem detectar essas alterações. O ensaio não demonstrou que passariam pelo pipeline inteiro.

Executar testes de consumo do ZIP descompactado em perfis descartáveis e usar os mesmos exemplos negativos para gerar e instalar. Validar a rejeição dos três casos e manter a reprodução byte a byte do caso válido. S02 é distinto porque o próprio consumidor aceita o bloco comentado.

### S04 · O resumo aceita medições contraditórias

**Observabilidade · baixa · confirmado · prioridade 4 · S.** [Leitor, linhas 83–129 e 193–211](https://github.com/aflbos/textfox/blob/834031b/tests/benchmark-summary.py#L83-L129) e [produtor, linhas 120–143](https://github.com/aflbos/textfox/blob/834031b/tests/waterfox-benchmark.py#L120-L143).

Em uma das três rodadas substituí mediana e p95 de total por zero, preservando componentes positivos. O resumo saiu normalmente. Em outro ensaio aceitou data de 2001 para o desempenho de uma build de 2026. Há validação individual, de identidade e duplicidade, porém faltam relações entre campos. As nove rodadas autênticas passaram na conferência adicional.

Para a metodologia atual, conferir cada quantil do total contra o maior quantil correspondente das etapas internas, com tolerância ao arredondamento. Evitar somar percentis. Sinalizar datas incompatíveis com a build e considerar relógios divergentes. Testar cenários válidos, históricos, datas discrepantes e totais impossíveis antes de emitir a tabela.

### S05 · Evidência de acessibilidade ainda depende da branch e de verificação humana

**Acessibilidade e CI · informativa · limite confirmado · prioridade 5 · S.** [.github/workflows/sine-installer.yml, linhas 13–44](https://github.com/aflbos/textfox/blob/834031b/.github/workflows/sine-installer.yml#L13-L44), MAINTENANCE.md, linhas 218–247.

A condição do job nativo restringe a prova ao push na branch de validação. A retenção é de 30 dias. NVDA 2026.3 em inglês e alto contraste real no Windows Server 2025 passaram em quatro combinações no Waterfox 6.7.10. Contraste amostrado de 12,11 a 16,29 para 1. A captura antecede a síntese. O foco da árvore é programático e o arraste sintético. A captura estreita a 200% mostra limitação de espaço para o texto auxiliar do endereço.

Registrar evidência vinculada ao código publicado, incluindo teste de teclado, fala e legibilidade a 200% em ambiente isolado autorizado. Verificar orientação horizontal e vertical. Se o commit mudar, documentar equivalência da árvore ou repetir a prova. Sem diagnóstico de falha geral de acessibilidade.

### S06 · A tendência de memória pede séries comparáveis mais longas

**Desempenho · informativa · variação confirmada, vazamento apenas hipótese · prioridade 6 · M.** [Coleta, linhas 103–128](https://github.com/aflbos/textfox/blob/834031b/tests/waterfox-memory.py#L103-L128) e [séries da CI](https://github.com/aflbos/textfox/actions/runs/49599545016).

No Windows, três rodadas de 2.000 ciclos tiveram variação residente de −0,66, +17,33 e +12,30 MiB. Mediana do heap de −1,13 MiB e processos filhos de +10,20 MiB. A inclinação residente mediana caiu de +0,58 para +0,23 MiB por 100 ciclos na segunda metade. No Linux em 200 ciclos o delta mediano passou de −7,24 para +4,39 MiB. Nenhuma das 783 amostras apresentou os nós ou callbacks rastreados vivos após coleta. As 783 incluem 81 da base.

Sem causa identificada. Repetir pares de 2.000 ciclos alternando também a ordem das versões, no mesmo host e build. Comparar segunda metade, heap, processos filhos, dispersão e objetos por rodada. Investigar se houver crescimento persistente comparado à base. Evitar limite universal derivado de três medições.

### O que melhorou no desempenho

Medianas entre três pares intercalados no Linux, Waterfox 6.7.9, 500 abas. Base 51c477f. Tempo por recolhimento e expansão.

|Métrica|Base|F19|Variação|
|---|---:|---:|---:|
|Guias simples|6,766 ms|0,525 ms|−92,23%|
|Guias profundas|7,335 ms|0,684 ms|−90,68%|
|Total simples|70,82 ms|61,71 ms|−12,86%|
|Total profundo|82,69 ms|67,09 ms|−18,86%|
|P95 profundo|86,61 ms|78,26 ms|−9,64%|
|Arraste|2,03 ms|2,08 ms|+0,05 ms|

O total profundo melhorou em três pares e o simples em dois. A variação do arraste é pequena e o p95 mediano caiu de 2,79 para 2,71 ms. O desenho das guias explica parte do ganho. Medições locais no Windows de 16,72 ms para o total profundo e 0,56 ms nas guias mostram a importância do trabalho residual de layout. A comparação entre sistemas não isola o efeito do código.

## 9. Módulos

|Módulo|Responsabilidade|Nota|Risco|Limite|
|---|---|---:|---|---|
|CSS e SVG|Interface e conteúdo|9,3|Baixo|S05|
|tab-move-menu|Menus e linhas|9,2|Médio|Layout, API privada|
|tab-drop-position|Arraste e ordem|9,1|Médio|Mudanças no TreeTabsDnD|
|pinned-favicons|Ícones e eventos Places|9,0|Baixo|Temporização assíncrona|
|profile-installer|Perfis Bash|8,8|Médio|S01 e S02|
|install-sine|Registro e pacote|9,0|Médio|S01|
|Home Manager e wrapper|Instalação e recuperação|9,3|Baixo|Compatibilidade com Gecko|
|release.py|Distribuição|9,0|Baixo|S03|
|benchmark-summary|Comparação de séries|8,9|Baixo|S04|
|Suítes e CI|Regressão|9,6|Baixo|S05 e S06|

As notas dos módulos são diagnósticas e não entram novamente no cálculo.

## 10. Dívida técnica

**Baixa no conjunto.** Arquitetura e documentação têm dívida baixa. Implementação e testes concentram o custo nas regras repetidas dos canais. Infraestrutura tem dívida baixa pela restrição de gatilhos. Dependências têm risco moderado de adaptação às APIs privadas do Gecko. A atenção em segurança se concentra no alcance do código de perfil e na seleção de arquivos. A variação de memória pode ser acompanhada sem reescrever o mecanismo de abas.

## 11. Prioridades

|Ordem|Melhoria|Impacto|Esforço|Risco atual|Ganho|
|---|---|---|---|---|---|
|1|S01 restringir cópia|Alto|M|Médio|Previsibilidade do conteúdo instalado|
|2|S02 validar declarações ativas|Médio|S|Baixo|Evitar falso sucesso|
|3|S03 testar o ZIP pelo consumidor|Médio|M|Baixo|Detectar pacote incoerente|
|4|S04 relacionar métricas|Médio|S|Baixo|Evitar comparação enganosa|
|5|S05 preservar prova nativa|Médio|S|Residual|Rastrear releases|
|6|S06 comparar séries longas|Médio|M|Incerto|Distinguir ruído de crescimento sustentado|

## 12. Ganhos rápidos

Adicionar um caso de bloco comentado ao teste Bash, uma linha impossível ao teste do leitor e o link imutável para a evidência de acessibilidade nas notas de versão. São mudanças localizadas com critérios de aceitação claros.

## 13. Plano de evolução

|Fase|Objetivo e ordem|Dependência|Esforço|Conclusão e benefício|
|---|---|---|---|---|
|20|S01 e S02, restringir cópia e validar preferências|Inventário atual|M|Extras ausentes, comentários rejeitados, configurações pessoais preservadas nos dois canais|
|21|S03 e S04, consolidar testes de consumo e medição|Casos da F20 para o ZIP. S04 independente|M|Três pacotes inválidos e tempos impossíveis sinalizados, ZIP e nove rodadas válidas preservados|
|22|S05, vincular evidência ao lançamento|Candidato definido e ambiente isolado|S|Matriz documentada por SHA, limitações explícitas, teclado e fala avaliados|
|23|S06, avaliar estabilidade prolongada|Referência congelada e leitor revisto|M|Séries pareadas de 2.000 ciclos, conclusão sobre tendência ou plano de investigação com dados|

## 14. Produção

**Pronto para produção com ressalvas**, no escopo de tema local nas versões testadas. Para uso imediato, escolher o pacote verificado. Priorizar S01 e S02 antes de ampliar o uso de instalações de cópias de trabalho. Para uma nova distribuição pública, seguir MAINTENANCE.md, linhas 319–347, com identificação de versão e evidências da revisão efetivamente publicada. A versão atual permanece igual à da main.

## 15. Parecer do arquiteto

1. A base é sólida, sustentada por testes de comportamento e recuperação.
2. A arquitetura é proporcional às formas de uso.
3. O código é profissional e sustentável com manutenção de compatibilidade.
4. A entrada é simples para CSS e exige conhecimento de Gecko e recuperação de perfil para scripts e instaladores.
5. A evolução incremental é segura com perfis descartáveis e comparação por revisão.
6. Destacam-se publicação em etapas, preservação de edições e medição por pares.
7. A decisão a rever é validar a lista e copiar um conjunto maior.
8. A maior fragilidade atual é a diferença entre os contratos dos canais.
9. O maior risco futuro é mudança nas APIs privadas do navegador.
10. A complexidade transacional é justificada. Há duplicação evitável na validação.
11. Simplificar primeiro as regras de seleção de arquivos e os exemplos de contrato.
12. Não há evidência para uma grande refatoração. Separar lógica de pintura quando precisar evoluir independentemente dos menus.
13. Manter a base e melhorar incrementalmente.
14. As cinco primeiras ações são limitar a cópia, rejeitar preferências inativas, testar consumo do ZIP, validar tempos cruzados e preservar a evidência nativa.
15. O projeto já superou 9. Para sustentar o patamar, automatizar os novos casos e manter séries comparáveis nas atualizações.

## 16. Resumo padronizado

|Indicador|Resultado|
|---|---|
|Projeto|Textfox Waterfox|
|Nota geral ponderada|9,169 → 9,2/10|
|Classificação geral|Excelente|
|Arquitetura e design|9,2|
|Qualidade e legibilidade|9,1|
|Correção e confiabilidade|9,1|
|Segurança|8,9|
|Performance|9,2|
|Persistência|9,2|
|Testes e qualidade|9,6|
|Manutenibilidade|9,2|
|Escalabilidade e resiliência|9,1|
|Dependências|8,7|
|DevOps e infraestrutura|9,5|
|Observabilidade|8,9|
|Documentação e experiência Dev|9,3|
|Frontend e experiência do usuário|9,3|
|APIs e integrações|9,0|
|Dívida técnica|Baixa|
|Problemas críticos|0|
|Problemas de alta severidade|0|
|Problemas de média severidade|1|
|Problemas de baixa severidade|3|
|Oportunidades informativas|2|
|Prontidão para produção|Com ressalvas|
|Esforço geral de melhoria|M|
|Percentual ponderado avaliado|100%|
|Confiança da avaliação|Alta nas reproduções, moderada na extrapolação|
|Principal qualidade|Regressão e recuperação reproduzíveis|
|Principal fragilidade|Conteúdo copiado além do inventário|
|Primeira ação recomendada|S01, seleção explícita de arquivos|
