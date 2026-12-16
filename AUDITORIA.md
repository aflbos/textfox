# Relatório de auditoria técnica · Textfox Waterfox

## 1. Identificação do projeto

16 de dezembro de 2026 · `main` · [8964c476c87d6536c86a7dd5b9ea1ab61120ff89](https://github.com/aflbos/textfox/commit/8964c476c87d6536c86a7dd5b9ea1ab61120ff89) · versão 1.0.0-waterfox.3. [Comparação desde a Fase 19](https://github.com/aflbos/textfox/compare/834031b...8964c47) com 18 arquivos alterados, 1.195 inserções e 60 remoções. A árvore publicada é idêntica à de `b0faff2`, usada nos pares da Fase 23. O identificador embutido no pacote muda com o commit.

Tema de interface Gecko para uso pessoal, com integração opcional ao Sine e suporte a árvores de abas do Waterfox. A entrega inclui CSS e SVG, scripts privilegiados JavaScript, Bash, PowerShell, Nix, ferramentas Python, testes Node e GitHub Actions.

Inventário por arquivos rastreados e linhas físicas, incluindo comentários e linhas em branco. Dos 285 arquivos, a métrica de código abaixo exclui documentação, dados, SVG, ferramentas auxiliares de consulta ao Firefox, dependências externas e artefatos de build. Não mede autoria individual nem atribui código herdado ao fork.

|Grupo|Arquivos|Linhas|
|---|---:|---:|
|Produto, módulos Nix e distribuição|37|6.051|
|Testes e medições|33|6.950|
|YAML de automação e configuração|5|391|
|Total|75|13.392|

Análise estática dirigida por risco em todas as camadas, comparação do histórico, execução local e exame dos artefatos. O foco foi a instalação, o ciclo de vida dos scripts, a interface acessível e a evidência das quatro fases recentes. Sem revisão manual linha por linha dos 285 arquivos, inspeção artística de todos os ícones, varredura externa de dependências, testes invasivos, publicação de release ou uso do perfil pessoal. Não foram corrigidos arquivos de implementação. Este relatório substitui a fotografia anterior, [preservada no histórico](https://github.com/aflbos/textfox/blob/8964c47/AUDITORIA.md).

## 2. Resumo executivo

**9,230/10, arredondado para 9,2. Excelente. Pronto para produção com ressalvas** no escopo de um tema pessoal para builds testados. Maturidade alta, dívida baixa, prioridade de intervenção localizada. A melhora de 0,061 desde a Fase 19 fica oculta no arredondamento. A evolução acumulada é de 1,801 ponto.

A distribuição ficou mais previsível. O instalador limita o que copia, a CI instala o ZIP, a prova de acessibilidade acompanha o commit e os benchmarks alternam a ordem das revisões. O tema e os scripts de execução não mudaram desde a última auditoria. O investimento recente reduziu o risco de entrega e melhorou o diagnóstico. Não há base para atribuir ganho de velocidade à Fase 23.

A principal fragilidade é a diferença entre o que uma validação aprovada garante e o que o navegador realmente interpreta. O caso mais acionável envolve preferências entregues fora do formato oficial. Nenhum dos cinco casos negativos novos foi observado no pacote ou nas medições genuínas. O maior risco de continuidade continua sendo a dependência de interfaces privadas do Gecko e do Waterfox. Confiança alta no conteúdo e nos caminhos reproduzidos, moderada para futuras versões, uso contínuo e experiência humana com tecnologia assistiva.

### Evidência produzida nesta auditoria

- `python -B tests/check.py` aprovou sintaxe de 49 arquivos, 35 testes Node e 27 Python, incluindo 4 de evidência nativa. O Waterfox 6.7.10 passou em 67/67 cenários completos e 26/26 de acessibilidade Gecko em perfis temporários. Foi usado o lançador local com prazos maiores de transporte e espera de inicialização, preservando as asserções. Suítes podem se sobrepor.
- 187 SVG com raiz válida, 30 variáveis de tema e 18 controles Sine. Reconstrução e verificação do ZIP com 233 entradas. ZIP, release.json e SHA256SUMS idênticos aos baixados da CI Linux do merge. SHA-256 do ZIP `445b2139ffbbb2a450a21ac1942a29f2999f188e5eead0ad95ce59fdd0eca43c`.
- Conferência do manifesto nativo do merge, das quatro transcrições e de 14 PNGs com CRC dos blocos, descompressão e término do arquivo. Reprocessamento dos 48 JSONs da Fase 23 e reprodução dos dois resumos originais. Os 32.000 ciclos longos não foram repetidos para esta auditoria.
- Casos adversos V01 a V05 executados com dados em memória ou cópias em diretórios descartáveis. A leitura da preferência efetiva usou o serviço de preferências e o DOM do Waterfox. A leitura do DOM confirmou a presença de `#urlbar-input`.

### Evidência reaproveitada

- No merge foram consultados [Waterfox 6.7.9 e 6.7.10](https://github.com/aflbos/textfox/actions/runs/49883952320), [Sine e NVDA](https://github.com/aflbos/textfox/actions/runs/49883952599), [Nix, Home Manager, Firefox e ESR](https://github.com/aflbos/textfox/actions/runs/49883952496) e [instaladores](https://github.com/aflbos/textfox/actions/runs/49883952409). Waterfox, Sine, Nix e Ubuntu passaram. Às 16h34 de Brasília o job de macOS do merge ainda aguardava executor. A anexação manual a uma release foi omitida por projeto.
- A Fase 23 registrou 23 testes rápidos, 18 de aparência, 10 de perfil Nix, 3 do painel Sine, 19 Bash, 22 em cada PowerShell 5.1 e 7 e o bundle CSS Nix. [Instaladores da revisão de conteúdo idêntico](https://github.com/aflbos/textfox/actions/runs/49850939183) passaram em Ubuntu e macOS após nova tentativa por falta de executor. A [prova nativa dessa revisão](https://github.com/aflbos/textfox/actions/runs/49850939379) passou após timeout do Marionette. Não se somam essas contagens como cobertura única.

### Revisão dos achados da Fase 19

|ID|Resultado observado|Limite atual|
|---|---|---|
|S01|Bash e PowerShell copiam itens enumerados e validam a área de preparação. `tools/profile-installer.sh` 276–334 e `tools/install-sine.ps1` 63–90, 333–347.|O digest da lista protege os nomes. A autenticidade depende da origem do pacote.|
|S02|O bloco comentado é rejeitado na instalação opcional de user.js.|V01 trata uma declaração em duas linhas.|
|S03|O gerador rejeita a lista vazia, o ID vazio e o arquivo só com comentário. `tests/release-consumption.py` instala o ZIP em perfis temporários.|V02 trata controles referidos apenas em comentários CSS.|
|S04|O leitor rejeita quantis incompatíveis e data anterior à build. `tests/test_reports.py` preserva exemplos negativos.|V05 trata a duração interna da série.|
|S05|Matriz nativa por revisão, ZIP, execução e tentativa, retenção de 90 dias e opção de anexar à release correspondente.|V03, V04 e V06 delimitam a força da evidência. Revisão humana pendente.|
|S06|Quatro pares com ordem alternada por sistema. Sem excesso sustentado atribuível à revisão.|Monitorar filhos no Windows. V07 trata o custo de perder uma série interrompida.|

## 3. Placar de qualidade técnica

|Dimensão|Nota|Peso|Classificação|Justificativa|
|---|---:|---:|---|---|
|Arquitetura e design|9,2|13%|Excelente|Limites claros entre tema e integração|
|Qualidade e legibilidade|9,1|10%|Excelente|Código organizado com regras duplicadas|
|Correção e confiabilidade|9,2|13%|Excelente|Cópia por inventário e recuperação|
|Segurança|9,1|12%|Excelente|Material instalado mais restrito|
|Performance|9,2|7%|Excelente|Sem mudança no caminho de execução|
|Persistência|9,3|5%|Excelente|Preservação de perfil e registro|
|Testes e qualidade|9,6|10%|Excelente|Cobertura real e casos negativos|
|Manutenibilidade|9,2|8%|Excelente|Inventário gerado e protocolos comuns|
|Escalabilidade e resiliência|9,3|5%|Excelente|Referência prolongada e pareada|
|Dependências|8,7|3%|Muito bom|APIs privadas e versões fixadas|
|DevOps e infraestrutura|9,5|4%|Excelente|Matriz multiplataforma e ZIP por SHA|
|Observabilidade|9,2|2%|Excelente|Relatórios reproduzíveis com origem|
|Documentação e experiência Dev|9,4|3%|Excelente|Guia de manutenção reproduzível|
|Frontend e experiência do usuário|9,3|3%|Excelente|Contraste e foco em ambiente nativo|
|APIs e integrações|9,0|2%|Excelente|Degradação por capacidade|

```text
Arquitetura e design                █████████▎ 9,2
Qualidade e legibilidade            █████████▏ 9,1
Correção e confiabilidade           █████████▎ 9,2
Segurança                           █████████▏ 9,1
Performance                         █████████▎ 9,2
Persistência                        █████████▍ 9,3
Testes e qualidade                  █████████▋ 9,6
Manutenibilidade                    █████████▎ 9,2
Escalabilidade e resiliência        █████████▍ 9,3
Dependências                        ████████▊  8,7
DevOps e infraestrutura             █████████▌ 9,5
Observabilidade                     █████████▎ 9,2
Documentação e experiência Dev      █████████▌ 9,4
Frontend e experiência do usuário   █████████▍ 9,3
APIs e integrações                  █████████  9,0
```

**Cálculo** — soma das notas multiplicadas pelos respectivos pesos de 923,0, dividida por 100. Peso avaliado de 100%. Persistência cobre arquivos de perfil, preferências e recuperação. Integrações incluem Gecko e Sine. Banco relacional, API HTTP própria, autenticação de servidor e escalonamento de backend não fazem parte do produto.

### Histórico completo

|Dimensão|Peso|Inicial|F4|F7|Parecer F11|Auditoria F11|F15|F19|F23|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Arquitetura e design|13%|8,0|8,6|8,8|9,1|9,1|9,2|9,2|9,2|
|Qualidade e legibilidade|10%|7,7|8,3|8,6|9,0|9,0|9,0|9,1|9,1|
|Correção e confiabilidade|13%|6,7|8,1|8,6|9,2|8,6|8,9|9,1|9,2|
|Segurança|12%|7,3|8,2|8,6|8,8|8,8|8,8|8,9|9,1|
|Performance|7%|7,6|8,3|8,5|8,8|8,8|8,9|9,2|9,2|
|Persistência|5%|7,4|8,2|8,5|9,1|8,8|9,1|9,2|9,3|
|Testes e qualidade|10%|8,1|8,7|9,2|9,6|9,2|9,5|9,6|9,6|
|Manutenibilidade|8%|7,1|8,2|8,6|9,1|9,0|9,2|9,2|9,2|
|Escalabilidade e resiliência|5%|7,1|7,9|8,4|8,8|8,8|8,9|9,1|9,3|
|Dependências|3%|7,3|8,4|8,6|8,7|8,7|8,7|8,7|8,7|
|DevOps e infraestrutura|4%|7,5|8,5|9,1|9,5|9,2|9,5|9,5|9,5|
|Observabilidade|2%|6,9|7,6|8,0|8,5|8,3|8,8|8,9|9,2|
|Documentação e experiência Dev|3%|7,8|8,4|9,0|9,2|9,1|9,3|9,3|9,4|
|Frontend e experiência do usuário|3%|6,8|8,3|8,3|8,8|8,8|9,0|9,3|9,3|
|APIs e integrações|2%|7,1|8,1|8,6|9,0|8,8|8,9|9,0|9,0|
|Ponderada|100%|7,429|8,304|8,675|9,065|8,901|9,062|9,169|9,230|

Todos os totais foram recalculados com os mesmos pesos. O parecer da Fase 11 foi preliminar e é mantido separado da auditoria que o revisou. As notas históricas são as publicadas, sem aplicação retroativa de novos ensaios. Os números são julgamento técnico com pesos fixos. A precisão aritmética de três casas serve à comparação, sem implicar precisão estatística equivalente.

## 4. Visão arquitetural

```mermaid
flowchart LR
  Git[Arquivos rastreados] --> ZIP[Pacote por commit]
  ZIP --> Bash[Instalador de perfil]
  ZIP --> Sine[Instalador Sine]
  Git --> Nix[Home Manager ou wrapper]
  Bash --> Perfil[Perfil Gecko]
  Nix --> Perfil
  Sine --> Perfil
  Perfil --> UI[userChrome e userContent]
  Sine --> JS[Scripts na janela do navegador]
  JS --> Gecko[Abas, árvore e Places]
  ZIP --> Teste[Testes em perfis isolados]
  Teste --> Prova[Relatórios, capturas e hashes]
```

O CSS define a aparência e as preferências selecionam regras. Em `chrome/userChrome.css` 7–22, defaults antecede Sine e configuração pessoal. Em `chrome/userContent.css` 7–13, a configuração de conteúdo é separada para não propagar seletores pessoais da interface às páginas. O Nix gera a configuração estruturada. Home Manager preserva entradas preexistentes em arquivos próprios e o wrapper materializa duas folhas concatenadas via AutoConfig.

Os scripts opcionais usam o estado de abas do navegador. O menu muda o parentesco e reconcilia a ordem da faixa. O arraste avalia o destino e preserva descendentes. O script de ícones acompanha mudanças assíncronas do Places. A fronteira de confiança é o perfil que carrega código privilegiado. O registro Sine, as cópias anteriores e os marcadores locais são a persistência operacional. Não há servidor próprio a administrar.

## 5. Pontos fortes a preservar

- `chrome/tab-move-menu.uc.js` 246–321 e 429–462 combina pintura parcial com caminho completo e revalida o contexto antes de desvincular. `chrome/tab-drop-position.uc.js` 510–542 recusa destinos no próprio ramo e sincroniza a subárvore. Os testes exercitam cancelamento, irmãos e ramos recolhidos.
- `chrome/pinned-favicons.uc.js` 46–119 evita que uma resposta antiga apague um ícone posterior e encerra ouvintes no descarregamento. Preservar testes de ordenação assíncrona.
- `nix/pkgs/install-profile.js` 158–204 prepara ambos os fluxos antes de publicar e confere a propriedade de cada destino antes de reverter. A reversão é de melhor esforço. Preservar a simulação de conflito com edição externa.
- `tools/release.py` 157–180 verifica identidade, entradas, referências e contrato dos instaladores. A reconstrução a partir do Git permite comparar bytes entre sistemas diferentes.
- `tests/benchmark-summary.py` 261–320 verifica identidade, ordem e formato antes de imprimir a comparação. O uso de diferenças dentro do par reduz o efeito da ordem de execução. A ausência de limite universal para memória é apropriada à dispersão observada.

## 6. Resumo quantitativo

|Severidade|Quantidade|Percentual|
|---|---:|---:|
|Crítica|0|0%|
|Alta|0|0%|
|Média|0|0%|
|Baixa|5|71,4%|
|Informativa|2|28,6%|
|Total|7|100%|

|Momento|Crítica|Alta|Média|Baixa|Informativa|Total|
|---|---:|---:|---:|---:|---:|---:|
|Inicial|0|1|8|6|1|16|
|F4|0|0|4|4|2|10|
|F7|0|0|2|2|2|6|
|Parecer F11|0|0|0|0|2|2|
|Auditoria F11|0|0|2|2|2|6|
|F15|0|0|1|3|2|6|
|F19|0|0|1|3|2|6|
|F23|0|0|0|5|2|7|

Por categoria há dois achados de distribuição, dois de qualidade da prova nativa, um de medição, um de legibilidade e um operacional. Por módulo primário há um no Bash, um no contrato CSS compartilhado, dois em accessibility_evidence, um no leitor de benchmarks, um na barra de endereço e um no workflow Waterfox. O mesmo erro de interpretação em três leitores conta uma vez. Oito anúncios alterados, duas orientações estreitas e várias séries com tempos alterados são ocorrências dos respectivos casos. A contagem aumentou com a ampliação dos testes negativos, enquanto o achado médio de cópia fora do inventário foi resolvido.

## 7. Análise por dimensão

|Dimensão|Nota|Evidência, limitação e melhoria|
|---|---:|---|
|Arquitetura e design|9,2|A ordem de imports e o registro de scripts em theme.json isolam a aparência geral das operações privilegiadas. O menu ainda agrega pintura e estado. Extrair apenas cálculos independentes quando houver nova demanda.|
|Qualidade e legibilidade|9,1|As funções de preparação e publicação têm responsabilidades identificáveis. A gramática distribuída entre Python, awk e PowerShell precisa de exemplos comuns, especialmente V01 e V02.|
|Correção e confiabilidade|9,2|A F20 eliminou cópia recursiva nos instaladores. Testes de interrupção preservam o conteúdo anterior. V01 mostra um limite nas fontes alteradas. Fechar a gramática antes de trocar arquivos.|
|Segurança|9,1|Inventário fixado, verificação dos arquivos e origem dos downloads reduzem exposição. Scripts têm privilégios da janela do navegador. Revisar escopo e procedência a cada release. Nenhuma auditoria externa de segurança foi presumida.|
|Performance|9,2|A pintura parcial e os testes de 500 abas sustentam a nota. Layout domina a árvore profunda no Linux. Repetir medições antes de otimizar. Não atribuir ganhos à instrumentação.|
|Persistência|9,3|Bash usa cópias anteriores, Sine mantém diário e Nix verifica o par de folhas. Falha entre duas publicações ainda exige recuperação. Manter testes de edição concorrente e interrupção.|
|Testes e qualidade|9,6|Os testes exercitam Sine, Gecko, Firefox ESR, instaladores e distribuição. Os exemplos V01–V05 mostram lacunas nos próprios testes. Não se infere porcentagem de linhas cobertas.|
|Manutenibilidade|9,2|O gerador e benchmark_contract.py reduzem divergências. CSS ainda é interpretado separadamente por três caminhos. Unificar casos de conformidade sem forçar nova dependência de instalação.|
|Escalabilidade e resiliência|9,3|A F23 cobre 16 séries de 2.000 ciclos com ordem equilibrada e dois builds. Limites de 500 abas e profundidade 11 não simulam toda navegação. Acompanhar o sinal dos filhos em outras máquinas.|
|Dependências|8,7|flake.lock, hashes dos navegadores e ações fixadas favorecem reprodutibilidade. Para alcançar 9, comprovar degradação segura em mudanças de TreeTabsDnD e executar de forma recorrente a próxima versão candidata sem substituir o conjunto estável.|
|DevOps e infraestrutura|9,5|O pipeline testa o pacote e retém provas nativas. A execução longa reúne medições e layout na mesma etapa. V07 propõe diagnósticos de falha separados e progresso visível.|
|Observabilidade|9,2|O leitor rejeita mistura de revisão, ordem e build. A prova nativa registra ambiente e capturas. Corrigir V03–V05 para reforçar a interpretação de estados, arquivos e tempos.|
|Documentação e experiência Dev|9,4|MAINTENANCE.md cobre ordem dos pares, falhas, recuperação e publicação. Explicitar como distinguir evidência arquivada de avaliação humana e como tratar uma série interrompida.|
|Frontend e experiência do usuário|9,3|Os dois modos e escalas passaram, com mínimo de 12,11 para 1 no conjunto amostrado. V06 requer controle nativo para decidir sobre a dica estreita. A síntese de voz não foi ouvida por uma pessoa.|
|APIs e integrações|9,0|A função supports e as verificações de contexto reduzem falhas com APIs ausentes. A semântica dos métodos internos pode mudar mesmo mantendo a assinatura. Testar parentesco e ordem após mudanças upstream.|

### Medições de desempenho e memória

[Execução de referência no Linux](https://github.com/aflbos/textfox/actions/runs/49850939329). Comparação A = `922ecb1` e B = `b0faff2`, quatro pares AB, BA, AB, BA por host. As revisões usam o mesmo código de execução e de coleta. Cada lado executou 18 cenários, 50 ciclos curtos e 2.000 longos por rodada. Séries longas com duas janelas e 100 abas de teste por janela. Usou-se Waterfox 6.7.10 no Windows e 6.7.9 no Linux. Os resultados dos dois ambientes ficam separados.

|Mediana por rodada|Windows A|Windows B|Linux A|Linux B|
|---|---:|---:|---:|---:|
|Árvore simples, 500 abas, ms|14,970|18,369|77,395|78,698|
|Árvore profunda, 500 abas, ms|28,560|21,065|95,799|93,388|
|P95 profundo, ms|38,157|35,268|106,643|108,085|
|Arraste, ms|3,369|3,771|2,899|3,097|
|Variação residente longa, MiB|−36,790|−40,640|19,500|18,545|
|Inclinação residente final|−4,670|−4,672|0,303|0,197|
|Inclinação do heap final|0,037|0,072|0,449|0,112|
|Inclinação dos filhos final|−0,038|0,023|0,051|0,052|

Inclinações em MiB por 100 ciclos, de 1.000 a 2.000. A diferença de medianas pode divergir da mediana das diferenças por par. Para o total profundo, a diferença pareada B menos A foi −4,625 ms no Windows com desvio absoluto mediano de 9,228 ms, e −2,822 ms no Linux com desvio de 1,836 ms. A alta de 24,1% anterior no Linux não se repetiu. O arraste teve diferença pareada de +0,206 ms no Linux. A observação não permite atribuir a variação à revisão.

As 288 execuções de cenários e 32.800 ciclos, incluindo os 800 curtos, geraram 3.312 amostras de memória sem nós ou callbacks monitorados vivos após coleta. No Windows a diferença pareada tardia dos filhos foi positiva nos quatro pares, mediana de +0,030 MiB por 100 ciclos. No Linux ficou abaixo de 0,001 em módulo. A diferença de cerca de 88 MiB entre variações do heap no Windows reflete níveis iniciais distintos que convergiram nas primeiras coletas. No Linux o aumento da memória residente desacelerou na metade final. Nenhum desses dados estabelece vazamento ou prova ausência de retenção fora dos objetos instrumentados. Renovar a investigação por processo se a tendência dos filhos reaparecer junto com crescimento sustentado entre blocos.

## 8. Catálogo de problemas

IDs V01 a V07 desta auditoria. Arquivos e linhas referem-se ao merge auditado. Nenhuma modificação dos casos de teste abaixo foi aplicada ao produto.

### V01 · Bash aceita uma preferência obrigatória desativada em duas linhas

**Confiabilidade de instalação · baixa · confirmado · prioridade 1 · S.** [prepare_preferences, linhas 351–375](https://github.com/aflbos/textfox/blob/8964c47/tools/profile-installer.sh#L351-L375) e [validate_user_js, linhas 101–117](https://github.com/aflbos/textfox/blob/8964c47/tools/release.py#L101-L117).

Na cópia extraída, acrescentei uma segunda declaração de `svg.context-properties.content.enabled` com quebra antes da vírgula e valor falso. Python rejeitou a linha 10. O awk ignorou as duas partes por não reconhecer a linha completa e preservou o primeiro valor verdadeiro. O Bash instalou a cópia. No Waterfox a preferência efetiva passou de verdadeira para falsa, com valor de usuário presente. A variante para a chave geral de folhas continuou verdadeira neste ambiente. Não se demonstrou desativação completa do tema.

Afeta quem instala uma fonte editada e aceita o user.js em perfil novo. Pode alterar a renderização de SVG e dificultar o suporte. O ZIP oficial e perfis com user.js preexistente não reproduzem o caso. Exigir que toda linha útil da distribuição corresponda à gramática booleana do empacotador. Testar quebra antes e depois da vírgula, última definição falsa, CRLF, comentários e recusa da instalação opcional. Confirmar que o erro antecede a publicação.

### V02 · Uma consulta CSS comentada ainda satisfaz o contrato do Sine

**Integração e distribuição · baixa · confirmado · prioridade 2 · M.** [release.py 149–155](https://github.com/aflbos/textfox/blob/8964c47/tools/release.py#L149-L155), [install-sine.ps1 153–168](https://github.com/aflbos/textfox/blob/8964c47/tools/install-sine.ps1#L153-L168), `tests/theme-contracts.test.mjs` 11–25 e 49–55, `chrome/sine.css` 53–57.

Comentei apenas o bloco de `textfox.sine.hideTitles` numa cópia. O contrato de distribuição aceitou e o PowerShell instalou o controle em registro temporário. Os validadores procuram a expressão no texto bruto. O teste Node também varre texto bruto, inclusive para imports. A inspeção estática desse terceiro caminho não equivale à execução de toda a CI com o arquivo alterado.

Uma edição futura pode deixar uma opção visível sem regra ativa. Normalizar comentários respeitando strings antes de extrair consultas e imports. Reutilizar os mesmos exemplos negativos nas três linguagens. Exigir rejeição da regra exclusivamente comentada, aceitação de uma ocorrência ativa e preservação de URLs e textos entre aspas. Manter uma prova do efeito computado da opção no Gecko.

### V03 · Um anúncio de seleção negada passa na verificação do NVDA

**Testes de acessibilidade · baixa · confirmado · prioridade 3 · S.** [validate_row 34–43](https://github.com/aflbos/textfox/blob/8964c47/tests/accessibility_evidence.py#L34-L43) e `tests/windows-accessibility.py` 106–112, 181.

Nas quatro combinações substituí as falas de entrada por `New Tab not selected` e as de retorno por `New Tab unselected`. Os oito anúncios foram aceitos. As linhas são unidas e a busca por substring encontra `selected` nos dois estados. Uma regressão de fala pode passar despercebida mesmo com foco correto. As transcrições reais do merge indicam seleção.

Verificar estado afirmativo e nome no mesmo anúncio pertinente, recusar negação explícita e testar estados opostos, linhas desconexas e exemplos autênticos. Delimitar a palavra sozinha ainda aceita `not selected`. Preservar as verificações funcionais independentes.

### V04 · Uma captura incompleta pode ser selada como evidência

**Integridade de evidência · baixa · confirmado · prioridade 4 · S.** [evidence 79–88](https://github.com/aflbos/textfox/blob/8964c47/tests/accessibility_evidence.py#L79-L88), `tests/test_accessibility_evidence.py` 37–42.

Reduzi em memória a captura horizontal de aba a 100% aos primeiros 20 bytes. A montagem do pacote aceitou assinatura e largura sem dados visuais. O hash detecta mudanças posteriores, mas também pode registrar um arquivo que já nasceu incompleto. Isso pode inutilizar revisão visual futura. As 14 capturas originais passaram na checagem independente.

Validar a leitura completa do PNG antes de gerar o manifesto, inclusive altura e dados decodificáveis. Usar uma imagem mínima válida nos testes positivos e rejeitar arquivo truncado, bloco inválido ou imagem vazia. Conferir novamente as quatro combinações reais.

### V05 · Séries de 2.000 ciclos com duração zero são aceitas

**Observabilidade · baixa · confirmado · prioridade 5 · S.** [validate_memory 150–159](https://github.com/aflbos/textfox/blob/8964c47/tests/benchmark-summary.py#L150-L159), [paired 261–283](https://github.com/aflbos/textfox/blob/8964c47/tests/benchmark-summary.py#L261-L283), `tests/waterfox-memory.py` 103–128.

Zerei todos os campos `seconds` em cópias das 16 séries de memória do Windows, mantendo contagens, timestamps UTC, bytes e agregados. Tanto a validação individual quanto a comparação dos quatro pares passaram. A série exige tempo não decrescente e ordena o começo de cada relatório. Não exige tempo total positivo. Um relógio ou exportador defeituoso pode gerar histórico temporal sem utilidade. A regressão por ciclos continua matematicamente válida.

Exigir avanço do tempo total com ciclos executados e detectar uma série que termine depois do início declarado da próxima, com tolerância explícita para relógios diferentes. Aceitar empates locais de arredondamento. Testar duração nula, sobreposição e os artefatos genuínos. As séries longas reais duraram entre 404,32 e 726,63 segundos no Windows e 808,84 a 827,87 no Linux.

### V06 · Dica da barra de endereço fica parcialmente visível a 200%

**Interface e acessibilidade · informativa · confirmado para o cenário medido · prioridade 6 · M.** [Medição 74–85](https://github.com/aflbos/textfox/blob/8964c47/tests/windows-accessibility.py#L74-L85) e [matriz do merge](https://github.com/aflbos/textfox/actions/runs/49883952599).

Na janela de 512 px CSS sobraram 151 px na horizontal e 193 px na vertical para texto estimado em 262 px. A 100% havia 546 px em ambas. O corte visual foi visto nas capturas da Fase 22 e a geometria se repetiu no merge. A fala de endereço está completa nos quatro casos. O menor contraste medido foi 12,11 para 1. A combinação de escala e espaço explica o corte. A contribuição específica do tema ainda não foi isolada.

Comparar com o estilo nativo na mesma largura e idioma, conferir teclado físico e voz com revisão humana em ambiente isolado. Se houver perda adicional causada pelo tema, ajustar o espaço sem comprometer foco ou ações. Se o limite for nativo, registrar a limitação com evidência comparativa. O teste sintético e a captura antes da síntese não certificam o uso humano.

### V07 · O workflow longo só arquiva resultados quando a etapa inteira passa

**Operação da CI · informativa · confirmado no fluxo, perda potencial · prioridade 7 · S.** [Workflow 81–130](https://github.com/aflbos/textfox/blob/8964c47/.github/workflows/waterfox-smoke.yml#L81-L130).

As oito rodadas, a comparação e o ensaio de layout dividem uma etapa. O envio exige sucesso. Uma falha tardia pode deixar apenas os logs, sem os JSONs de rodadas já medidas. Não houve perda na execução analisada. Só os oito ensaios longos de Linux consumiram mais de 100 minutos. O custo é maior para diagnóstico e repetição de CI.

Publicar progresso por par e separar diagnósticos parciais dos artefatos válidos. Testar falha controlada no último estágio em ambiente descartável. Exigir diagnóstico das rodadas completas, ausência de resumo aprovado e impossibilidade de reutilização automática de pares incompletos. Uma etapa final de falha isolada não garante captura se o executor for encerrado abruptamente.

## 9. Avaliação individual dos módulos

|Módulo|Responsabilidade|Nota|Risco|Limite principal|
|---|---|---:|---|---|
|CSS e SVG|Interface, conteúdo e ícones|9,3|Baixo|V06 e compatibilidade de seletores|
|tab-move-menu|Menu, vínculos e pintura|9,2|Médio|Responsabilidades múltiplas e APIs privadas|
|tab-drop-position|Arraste e ordem da subárvore|9,1|Médio|Dependência de TreeTabsDnD|
|pinned-favicons|Ícones, eventos e respostas do Places|9,0|Baixo|Temporização de callbacks|
|profile-installer|Instalação e recuperação Bash|9,0|Baixo|V01|
|install-sine|Registro, atualização e recuperação|9,1|Baixo|V02|
|Home Manager e wrapper Nix|Configuração e entrega por perfil|9,3|Baixo|Mudanças de APIs Gecko e reversão entre dois arquivos|
|release.py|Contrato e ZIP reconstruível|9,2|Baixo|V02|
|benchmark-summary|Validação e comparação de séries|9,2|Baixo|V05|
|accessibility_evidence|Prova nativa e manifesto|8,9|Baixo|V03 e V04|
|Suítes e CI|Regressão e distribuição|9,6|Baixo|V07 e filas externas|

Notas diagnósticas, sem dupla ponderação. A matriz automatizada e a recuperação do wrapper são destaques. A prova de acessibilidade tem a maior margem de melhoria local. A manutenção mais sensível à evolução de terceiros está nos dois scripts de árvore.

## 10. Dívida técnica

**Baixa no conjunto.** A principal fonte de custo é implementar a mesma regra de distribuição em ambientes diferentes. Uma sintaxe simples com os mesmos exemplos válidos e inválidos é preferível a exigir Python na instalação Bash.

|Tipo|Situação e custo de evolução|
|---|---|
|Arquitetural|Menu, cor, relações e pintura convivem em um script. Extrair funções puras quando houver outra alteração funcional, mantendo carregamento independente.|
|Implementação|V01 e V02 exigem alinhar leitura de preferências e CSS. As divergências têm custo imediato de suporte.|
|Testes|V03–V05 pedem exemplos que hoje passam indevidamente. A cobertura humana está incompleta.|
|Documentação|Há instruções de recuperação e contratos. Falta explicitar os limites de validade de uma captura e do anúncio de estado.|
|Infraestrutura|V07 aumenta o custo de repetir rodadas. A fila de macOS é externa ao código.|
|Dependências|APIs privadas mudam sem compromisso de estabilidade. Fixar builds permite comparação, mas não antecipa toda quebra futura.|
|Segurança|Código com privilégios do navegador requer origem confiável. Hash e reconstrução conferem integridade relativa. Não substituem comprovação independente de autoria. Não houve incidente observado.|

## 11. Ranking de melhorias

|Prioridade|Melhoria|Impacto|Esforço|Risco atual|Benefício esperado|
|---:|---|---|---|---|---|
|1|V01, validar toda linha útil do user.js|Alto no fluxo afetado|S|Baixo|Evitar configuração inativa em perfil novo|
|2|V02, separar código CSS ativo de comentários|Médio|M|Baixo|Evitar controles sem efeito|
|3|V03, distinguir seleção e negação no NVDA|Médio|S|Baixo|Detectar anúncio incorreto|
|4|V04, verificar integridade visual antes de arquivar|Médio|S|Baixo|Manter capturas utilizáveis|
|5|V05, validar duração real|Médio|S|Baixo|Preservar histórico utilizável|
|6|V06, comparar layout estreito e teclado com o nativo|Localizado|M|Residual|Definir se há ajuste útil de interface|
|7|V07, separar progresso e diagnósticos da CI|Operacional|S|Residual|Reduzir custo de investigação|

## 12. Melhorias rápidas

1. Acrescentar ao conjunto compartilhado uma preferência SVG dividida antes da vírgula. Uma falha do consumidor ficará visível já na validação do pacote.
2. Incluir as duas formas negativas de seleção e a captura de 20 bytes como testes que devem falhar. Não exigem inicializar o NVDA.
3. Acrescentar duração total nula ao teste de pares e registrar o número do par no resumo da CI. O primeiro protege a qualidade do histórico e o segundo facilita o acompanhamento de execuções longas.

## 13. Plano de evolução técnica

Sequência proposta, continuando a numeração do projeto. A auditoria não implementou as fases seguintes.

|Fase|Objetivo e IDs|Dependências|Esforço|Benefício e critério de conclusão|
|---|---|---|---|---|
|24 · Correções imediatas|V01 e V02, alinhar instalação e distribuição|Amostras comuns de user.js, CSS e perfis temporários|M|ZIP válido permanece instalável. Bash rejeita a declaração inválida antes da troca e o controle apenas comentado falha no gerador, no Sine e no teste Node.|
|25 · Estabilização|V03 e V04, qualificar a evidência nativa|Transcrições e PNGs válidos, matriz isolada|S|Oito negações e imagens inválidas são rejeitadas. As quatro combinações autênticas continuam aceitas.|
|26 · Melhoria estrutural|V05 e V07, validar tempo e preservar diagnóstico|Relatórios atuais e execução descartável de falha|M|Leitor aceita os 48 relatórios genuínos e rejeita tempo impossível. Fluxo interrompido fornece diagnóstico separado, sem certificar resultados incompletos.|
|27 · Otimização e excelência|V06, legibilidade estreita e revisão humana|Ambiente isolado, controle nativo e avaliador disponível|M|Matriz por escala e orientação com foco, fala, legibilidade e decisão fundamentada sobre ajuste local. Repetir medições dos filhos se o sinal persistir.|

## 14. Prontidão para produção

**Pronto para produção com ressalvas** para o tema pessoal distribuído pelo caminho verificado e nos navegadores ensaiados. Não identifiquei impedimento crítico ou alto. Usar pacote de origem conhecida, preservar backup antes de atualizar e testar novas versões do navegador antes de ampliar suporte. O uso com exigência de certificação formal de acessibilidade depende de avaliação adicional. O parecer não garante compatibilidade futura nem instalação sobre perfis arbitrariamente modificados.

## 15. Parecer final do arquiteto

1. **A base é boa?** Sim. O ciclo de entrega é reproduzível e há testes de comportamento em navegadores reais.
2. **A arquitetura é adequada?** Sim. Tema declarativo, scripts opcionais e instalação por ambiente atendem ao produto.
3. **O código é profissional e sustentável?** Sim, com atenção aos contratos duplicados e à evolução do Gecko.
4. **É fácil assumir o projeto?** Sim para CSS e empacotamento. A árvore de abas requer estudo das APIs internas e prática com perfis descartáveis.
5. **É possível evoluir com segurança?** Sim, preservando testes de instalação, recuperação, cancelamento e limpeza de scripts.
6. **Decisões acertadas?** Separação de conteúdo, instalação por inventário, reversão condicionada à propriedade, matriz real e séries alternadas.
7. **Decisões equivocadas?** Inferir atividade de CSS por busca em texto bruto e aceitar palavras de estado sem interpretar negações.
8. **Maior fragilidade atual?** Divergência entre interpretação pelos validadores e pelos consumidores.
9. **Maior risco de continuidade?** Alteração das APIs privadas de árvore e arraste.
10. **Complexidade desnecessária?** Parte da repetição dos contratos pode ser reduzida. A recuperação transacional justifica boa parte da complexidade restante.
11. **O que simplificar?** Exemplos de conformidade dispersos e construção de relatórios.
12. **É necessária uma refatoração significativa?** Não há evidência para uma intervenção ampla. Separar cálculo de pintura de integração com eventos quando o módulo mudar.
13. **Estratégia recomendada?** Evolução incremental com provas de equivalência antes de mudar o comportamento.
14. **Cinco primeiras ações?** Fechar V01, testar V02 nos três consumidores, corrigir V03, validar imagens em V04 e reforçar o relógio em V05.
15. **O que falta para superar 9?** A nota global já supera 9. Para sustentá-la, antecipar mudanças de Gecko, reduzir falsos positivos e concluir a avaliação humana nas condições de uso estreito.

## 16. Resumo padronizado para comparação entre projetos

|Indicador|Resultado|
|---|---|
|Projeto|Textfox Waterfox · 8964c47|
|Nota geral ponderada|9,230/10 · 9,2 arredondada|
|Classificação geral|Excelente|
|Arquitetura|9,2|
|Qualidade do código|9,1|
|Confiabilidade|9,2|
|Segurança|9,1|
|Performance|9,2|
|Banco de dados|Sem SGBD. Persistência local 9,3|
|Testes|9,6|
|Manutenibilidade|9,2|
|Escalabilidade|9,3|
|Dependências|8,7|
|DevOps|9,5|
|Observabilidade|9,2|
|Documentação|9,4|
|Frontend|9,3|
|APIs e integrações|9,0|
|Dívida técnica|Baixa|
|Problemas críticos|0|
|Problemas de alta severidade|0|
|Problemas de média severidade|0|
|Problemas de baixa severidade|5|
|Oportunidades informativas|2|
|Prontidão para produção|Pronto para produção com ressalvas|
|Esforço geral de melhoria|M, incremental|
|Percentual ponderado avaliado|100%|
|Confiança da avaliação|Alta nos caminhos testados, moderada fora deles|
|Principal qualidade|Distribuição reconstruível com regressão em navegadores reais|
|Principal fragilidade|Diferenças de interpretação entre validação e uso|
|Primeira ação recomendada|V01, validar todas as linhas do user.js distribuído|
