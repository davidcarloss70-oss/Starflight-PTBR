# Starflight PT-BR • Mega Drive / Genesis

Tradução brasileira do Starflight para a edição USA/Europe v1.1, com editor para Windows. A fonte do jogo usa maiúsculas sem acentos.

## Jogar

O repositório inclui o patch e o editor. Use sua própria cópia original para gerar o arquivo **starflight_translated.bin**. Se esse arquivo de 2 MiB já estiver na pasta, abra-o diretamente no emulador de Mega Drive. Não aplique o IPS sobre ele.

A cópia de entrada se chama `Starflight (USA, Europe) (v1.1).md`. O arquivo `starflight_original.bin` de zero bytes é um marcador do repositório e pode continuar vazio. A ROM original e a traduzida ficam fora do Git nesta pasta.

## Aplicar em outra cópia original

Use **Starflight-PTBR-v1.1.ips** com um aplicador IPS e a ROM original de 1 MiB. Salve o resultado em outro arquivo. A versão japonesa, outras revisões e arquivos com cabeçalho adicional não foram testados.

Outra opção é colocar a ROM original junto do editor, com o nome `Starflight (USA, Europe) (v1.1).md`, e clicar em **Compilar ROM**. O editor também aceita `starflight_original.bin` e dá prioridade a esse arquivo se ele tiver conteúdo. Como o marcador vazio já é rastreado pelo Git, prefira o nome com extensão .md para manter a ROM fora do controle de versão.

| Arquivo | SHA-256 desta revisão |
| --- | --- |
| Original | `b3bbbdaa5700e6db2d2c2645ec73df4272daf43613b3d17fb4760fa584bcffe3` |
| Traduzido | `62c4ef86431d69d49e6b8afbe23539eaff5e663f286f8f2e8063b910072c4c9a` |

## Editar

1. Abra **StarflightTradutor.exe**. Busque a frase em inglês ou português.
2. Edite em maiúsculas, sem acentos. Preserve marcadores, espaços de preenchimento e quebras de linha indicadas por `r`. O editor avisa se o texto ultrapassar o espaço reservado.
3. Clique em **Aplicar alteração a este item** antes de selecionar outra linha. Use **Salvar tudo (JSON)** para gravar.
4. Clique em **Compilar ROM** para atualizar `starflight_translated.bin`. O patch IPS é gerado separadamente.

Itens protegidos incluem dados gráficos, nomes e alfabetos usados para digitar. O filtro de textos iguais também inclui palavras idênticas nos dois idiomas.

## Limites e testes

O catálogo tem 1.442 entradas. Nesta revisão, 1.338 tiveram o texto alterado e 104 foram preservadas. Esses números medem o catálogo e não representam uma porcentagem do jogo inteiro.

No Genesis Plus GX foram verificados o início, a entrada do nome do capitão, a primeira mensagem de Operações, a criação e atribuição de tripulação, o nome da nave, a saída da base, os menus em órbita, o salvamento e a retomada após reiniciar. A exploração incluiu ainda pilotagem do VT, mapa de superfície, inventário, reserva de combustível, resgate, sensores planetários e de naves, análise, registro de planeta e os quatro assuntos específicos de uma conversa com os Menestréis.

O teste de campanha usou o Genesis Plus GX com estados temporários na memória do emulador. O percurso começa em um jogo novo, passa pela base e chega à superfície. Para conferir cenas distantes entre si, o teste altera a data, os itens e a posição do veículo em situações específicas. A etapa final começa com a coleta do artefato e inclui o retorno à nave, a decolagem e a cerimônia. A ROM e o IPS não incluem os atalhos de teste.

| Grupo | O que foi conferido |
| --- | --- |
| Operações | 21 comunicados de 4620 em 25 páginas |
| Ruínas e registros | 40 entradas em 190 páginas, incluindo o diário e as pistas de localização |
| Artefatos | 17 descrições no painel de funções |
| Encerramentos | 7 causas de derrota e a mensagem da cerimônia de vitória |

A conferência de caracteres verifica o que o jogo exibe nas cenas listadas. Ela não avalia sozinha a qualidade da tradução. Ainda faltam uma partida completa sem intervenções, o teste de todas as variações de diálogo, o acesso a cada ruína pelo percurso normal e a verificação no console físico.

### Interface e mapas

Os títulos e os 20 botões de Pessoal, Operações, Estaleiro, Veículo Terrestre e Entreposto são imagens. O compilador agora reconstrói esses painéis em português. Os indicadores de voo, posição e distância no mapa estelar e a escala de altitude no pouso também foram alterados. Essas alterações gráficas não entram na contagem de textos.

Na seleção do local de pouso, mova a seta com o direcional. A confirma e C cancela. A correção anterior da borda foi mantida. Nesta revisão, a área da grade e da seta coincidiu pixel a pixel com a original em cinco capturas de teste, incluindo a transição para a superfície. O compilador bloqueia alterações que desloquem a instrução de pouso ou modifiquem os dados adjacentes.

Os minerais aparecem por extenso nas listas revisadas. Alguns comandos e indicadores usam abreviações, como COMB para combustível, BLIND para blindagem e VT para veículo terrestre. Os Thrynn conservam a fala sibilante. Nomes próprios, marcas, créditos originais e termos técnicos podem permanecer em inglês. Ainda pode haver textos embutidos em imagens ou sequências que não apareceram nos testes.

## Desenvolvimento

Use Python 3.11 com Tkinter. O editor, o compilador e os testes usam a biblioteca padrão.

```powershell
python compiler.py
python make_patch.py
python -m unittest -v
python translator_gui.py
```

Os testes de integração precisam da ROM local. Eles conferem os ponteiros, a soma do cabeçalho, a grade de pouso e a preservação das células fora dos títulos e botões. Depois de editar o catálogo, gere novamente o IPS antes de testar, pois o teste compara o resultado do patch com a compilação atual.

### Repetir o teste da campanha

O teste opcional `verificar_campanha.py` requer a ROM traduzida e o núcleo Genesis Plus GX para libretro, testado no Windows x64. Use o caminho de uma cópia confiável do núcleo.

```powershell
python verificar_campanha.py "C:\RetroArch\cores\genesis_plus_gx_libretro.dll"
```

O programa executa a sequência de comandos, identifica os caracteres de 8 × 8 pixels e compara letras, números e pontuação com o catálogo. Ele ignora espaços e quebras de linha. O teste pode acusar diferenças se a versão do núcleo mudar o tempo das ações, a resolução ou a paleta. Os estados ficam na memória durante o teste. O programa não lê nem grava partidas do jogador.

### Conferir as falas fora dos encontros

Acrescente a opção `--falas` para testar mais 546 textos de comunicação. Na revisão atual, eles ocuparam 1.251 páginas do leitor. Essa etapa cria uma cópia temporária da ROM e direciona o leitor de registros para as falas, em lotes de até 40. Os campos variáveis recebem exemplos de nomes de capitão, nave e assunto. Ao final, o script descarta a cópia.

```powershell
python verificar_campanha.py "C:\RetroArch\cores\genesis_plus_gx_libretro.dll" --falas
```

O teste confere os caracteres e a paginação no leitor de registros. A caixa de diálogo usada nos encontros tem outras dimensões. A escolha da resposta, o comportamento de cada espécie e a montagem dos nomes durante a conversa precisam de testes durante uma partida.

### Adaptação a outros jogos

O módulo `graphics.py` lê e grava blocos LZSS e monta imagens de 8 × 8 pixels com 4 bits por pixel. O utilitário `make_patch.py` gera e confere o IPS para os tamanhos desta edição. Para outro jogo de Mega Drive, primeiro identifique a revisão, a fonte, os códigos de controle, as tabelas de ponteiros, a compressão e o espaço disponível. Os endereços, limites de tela e ajustes de inicialização deste projeto são específicos de Starflight.

### Editor para Windows

Para gerar o executável Windows, instale PyInstaller no seu ambiente e execute `python -m PyInstaller --onefile --windowed --name StarflightTradutor translator_gui.py`. Copie o executável de `dist` para a pasta do catálogo. O argumento `--compilar` gera a ROM sem abrir a interface.

`extractor.py` e `auto_translate.py` trabalham em `texts_extracted.json`, separado do catálogo revisado. A tradução automática é opcional, requer requests e envia os trechos ao serviço externo de tradução. Não substitua o JSON revisado por uma extração automática.

O arquivo [COMO_FUNCIONA_E_LIMITACOES.txt](COMO_FUNCIONA_E_LIMITACOES.txt) registra o histórico do projeto e as limitações das versões anteriores.

## Créditos

- **[davidcarloss70-oss](https://github.com/davidcarloss70-oss)** — criação e coordenação do projeto, engenharia reversa, tradução original e ferramentas.
- **Claude (Anthropic)** — assistência na engenharia reversa e nas primeiras versões da tradução.
- **Codex (OpenAI)** — revisão do português e das pistas, recuperação de textos bloqueados, conclusão da tradução dos cinco painéis da base, correções no compilador e no editor, proteção da borda do mapa de pouso, correções em sensores, diálogos, registros e artefatos, testes automatizados de campanha, geração do IPS e testes no Genesis Plus GX.

Esta é uma tradução de fãs. Os créditos acima dizem respeito ao projeto de tradução.

## Crédito na abertura

A versão atual do patch mostra [davidcarloss70-oss](https://github.com/davidcarloss70-oss) por cerca de dois segundos antes da abertura original. Para obter a atualização, aplique o IPS atual à ROM original limpa.

![Crédito da tradução](credito.png)
