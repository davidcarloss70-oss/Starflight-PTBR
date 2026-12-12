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
| Traduzido | `2a58bd162e88929921e20b8e4397c45103b64da86948a2a20ad8c208ff068b2c` |

## Editar

1. Abra **StarflightTradutor.exe**. Busque a frase em inglês ou português.
2. Edite em maiúsculas, sem acentos. Preserve marcadores, espaços de preenchimento e quebras de linha indicadas por `r`. O editor avisa se o texto ultrapassar o espaço reservado.
3. Clique em **Aplicar alteração a este item** antes de selecionar outra linha. Use **Salvar tudo (JSON)** para gravar.
4. Clique em **Compilar ROM** para atualizar `starflight_translated.bin`. O patch IPS é gerado separadamente.

Itens protegidos incluem dados gráficos, nomes e alfabetos usados para digitar. O filtro de textos iguais também inclui palavras idênticas nos dois idiomas.

## Limites e testes

O catálogo tem 1.439 entradas. Nesta revisão, 1.332 tiveram o texto alterado e 107 foram preservadas. Esses números medem o catálogo e não representam uma porcentagem do jogo inteiro.

No Genesis Plus GX foram verificados o início, a entrada do nome do capitão, a primeira mensagem de Operações, a criação e atribuição de tripulação, o nome da nave, a saída da base, os menus em órbita, o salvamento e a retomada após reiniciar. A campanha completa e o hardware físico ainda não foram testados.

Alguns títulos, botões e indicadores gráficos permanecem em inglês. Para ajudar nos primeiros passos, use estas equivalências.

| Tela | Comandos |
| --- | --- |
| Personnel • Pessoal | Add cria um tripulante, Assign distribui as funções, Train abre o treinamento e Delete apaga a ficha |
| Ship Construction • Estaleiro | Name batiza a nave, Buy compra, Sell vende, Repair repara e TV indica o veículo terrestre |
| Operations • Operações | Prev volta, Repeat repete, More avança o texto e Next passa à próxima mensagem |
| Trade Depot • Comércio | Buy compra e Sell vende |
| Painel de voo | Fuel indica combustível, Shield escudo, Armor blindagem, Damage danos e Cargo carga |

Para reduzir riscos de corte, certos nomes de materiais e comandos usam abreviações. Os Thrynn conservam a fala sibilante. Os nomes próprios de espécies e personagens foram mantidos.

## Desenvolvimento

Use Python 3.11 com Tkinter. O editor, o compilador e os testes usam a biblioteca padrão.

```powershell
python -m unittest -v
python compiler.py
python make_patch.py
python translator_gui.py
```

Para gerar o executável Windows, instale PyInstaller no seu ambiente e execute `python -m PyInstaller --onefile --windowed --name StarflightTradutor translator_gui.py`. Copie o executável de `dist` para a pasta do catálogo. O argumento `--compilar` gera a ROM sem abrir a interface.

`extractor.py` e `auto_translate.py` trabalham em `texts_extracted.json`, separado do catálogo revisado. A tradução automática é opcional, requer requests e envia os trechos ao serviço externo de tradução. Não substitua o JSON revisado por uma extração automática.

O arquivo [COMO_FUNCIONA_E_LIMITACOES.txt](COMO_FUNCIONA_E_LIMITACOES.txt) registra o histórico do projeto e as limitações das versões anteriores.

## Créditos

- **[davidcarloss70-oss](https://github.com/davidcarloss70-oss)** — criação e coordenação do projeto, engenharia reversa, tradução original e ferramentas.
- **Claude (Anthropic)** — assistência na engenharia reversa e nas primeiras versões da tradução.
- **Codex (OpenAI)** — revisão do português e das pistas, conclusão da etapa de recuperação de textos bloqueados, correções no compilador e no editor, geração do IPS e testes de jogo no Genesis Plus GX.

Esta é uma tradução de fãs. Os créditos acima dizem respeito ao projeto de tradução.
