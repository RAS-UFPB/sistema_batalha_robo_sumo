# Sumô · Gerenciador de competição de robô sumô

Duas versões com as mesmas regras e o mesmo arquivo de configuração (`sumo_config.yaml`):

| Versão | Como abrir | Onde ficam os arquivos |
|---|---|---|
| **HTML** (`html/`) | abra `html/index.html` no navegador (Chrome/Edge recomendados) | na pasta escolhida em "📁 Escolher pasta", ou no próprio navegador |
| **Python** (`python/`) | `pip install pyyaml` e `python main.py` | ao lado do `main.py` (ou `python main.py outro.yaml`) |

O YAML é interoperável: dá para configurar numa versão e abrir na outra.

## Arquivos

- `sumo_config.yaml` – configuração. **Se não existir, é criado com valores padrão**; se existir, é lido.
  Pode ser editado à mão ou pela aba *Configuração* (que regrava o arquivo ao salvar).
- `sumo_config.estado.json` – partidas e resultados, salvo automaticamente a cada ação.

## Fluxo

1. **Configuração** – cadastre quantas equipes quiser (ou cole uma lista), defina grupos, pontuação,
   classificados e tempos. O card *Resumo* mostra na hora quantas partidas haverá e se cabe no tempo.
2. **Gerar competição** – distribui as equipes nos grupos (em ordem ou sorteado) e cria os jogos
   todos-contra-todos, intercalados por rodada para evitar que uma equipe lute duas vezes seguidas (com 4 ou menos equipes por grupo isso nem sempre é possível).
3. **Partidas** – clique numa partida (ou em *Próxima partida*) para marcar vencedor/empate.
   Yukos (pontos dentro da luta) são opcionais e servem de critério de desempate.
4. **Classificação** – pontos › vitórias › confronto direto › saldo de yukos › yukos pró › nome.
5. **Mata-mata** – os *N* melhores de cada grupo entram num chaveamento com sementes
   (1º só pega o 2º na final) e, quando possível, sem repetir confronto do mesmo grupo na 1ª rodada.
   Entre grupos de tamanhos diferentes vale o aproveitamento (pontos por jogo).
   Se o total não for potência de 2, os melhores ganham *bye*.
   Final e disputa de 3º são preenchidas automaticamente.
6. **Cronograma** – horário e arena de cada luta, término previsto e folga em relação ao tempo disponível.
7. **Ao vivo** – o que está em cada arena, fila de próximas lutas, cronômetro e pódio. Bom para telão
   (*Modo telão* no HTML, `F11` no Python).

## Configuração (`sumo_config.yaml`)

```yaml
competicao:
  nome: Competição de Robô Sumô
  local: ""
  data: ""
equipes:
  - Equipe 1
  - Equipe 2
fase_grupos:
  num_grupos: 1
  ida_e_volta: false
  permitir_empate: true
  pontos_vitoria: 3
  pontos_empate: 1
  pontos_derrota: 0
mata_mata:
  ativo: true                 # false = campeão é o líder do grupo único
  classificados_por_grupo: 4
  disputa_terceiro: true
tempo:
  inicio: "09:00"
  duracao_luta_min: 3
  preparacao_min: 2
  num_arenas: 1
  tempo_disponivel_min: 240
```

## Estrutura

```
html/
  index.html
  css/estilo.css
  js/config.js          leitura/validação/escrita do YAML
  js/torneio.js         regras: grupos, classificação, chaveamento, cronograma
  js/armazenamento.js   pasta (File System Access API) ou navegador
  js/app.js             interface
  js/vendor/js-yaml.min.js
python/
  main.py
  sumo/config.py        leitura/validação/escrita do YAML
  sumo/torneio.py       regras (mesmas do torneio.js)
  sumo/estado.py        resultados em JSON
  sumo/gui/             interface Tkinter
```
