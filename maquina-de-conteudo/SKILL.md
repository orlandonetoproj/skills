---
name: maquina-de-conteudo
description: "Transforma um vídeo longo (live, aula, podcast, vlog ou gravação falando) em semanas de conteúdo, com a marca da pessoa. De cada assunto saem cortes verticais legendados, carrossel, post estático, stories e texto, com a legenda de cada post, mais a gravação inteira editada para o YouTube e um calendário de postagem. Use sempre que a pessoa tiver um vídeo ou uma gravação e quiser cortes, reels, shorts, clipes, carrosséis ou posts a partir dele, mesmo que ela só diga 'aproveita essa live', 'faz uns cortes', 'transforma esse vídeo em post' ou 'repurpose this video'."
---

# Máquina de Conteúdo

Entra um vídeo longo de alguém falando. Cada assunto dele sai em cinco formatos: corte de vídeo, carrossel, estático, stories e texto, já com a legenda do post. O motor (pasta `motor/`) faz a parte braçal: transcreve, corta silêncio, enquadra no rosto, desenha as artes, põe legenda na tela. **Você é o editor-chefe**: o motor para em cada decisão, grava um pedido e espera a sua resposta.

Fale com a pessoa no idioma e no jeito dela. Ela não precisa saber que existe terminal, JSON ou pasta: conte só o que ela vai ver.

## Antes de tudo

1. **Pasta de trabalho.** A skill pode estar instalada num lugar só de leitura, então o trabalho fica fora dela. No computador da pessoa, use uma pasta que ela escolha. Num chat, use a pasta de trabalho da conversa. Defina e mantenha em todos os comandos: `export MAQUINA_PASTA="/caminho/maquina-de-conteudo"` (no Windows, `set`).
2. **Programas.** `python motor/maquina.py checar`. Faltou algo: `python -m pip install -r motor/requirements.txt`. O ffmpeg vem junto.
3. **Marca.** Se `$MAQUINA_PASTA/marcas/` está vazia, faça a entrevista de `references/entrevista.md` antes de qualquer vídeo. Sem ela, tudo sai com cara de post genérico. Já existe marca: pergunte só qual usar, se houver mais de uma.

## Rodar um vídeo

Ponha o vídeo em `$MAQUINA_PASTA/entrada/` e rode:

```
python motor/maquina.py rodar video.mp4 --marca nome-da-marca
```

- Para testar a cara antes de tudo, use só um pedaço: `--de 0 --ate 600` (segundos). Em vídeo de mais de 30 minutos, ofereça isso.
- **Rode em segundo plano, com a saída num arquivo**, e vá olhando. A transcrição e os cortes demoram; num computador comum, conte de uma a duas vezes a duração do vídeo. Se o processo cair, rode o mesmo comando: ele continua de onde parou.
- Avise a pessoa quanto deve levar e dê notícia quando mudar de etapa.

**Quando o comando termina com código 3**, ele está esperando você. A mensagem diz qual pedido ler (`trabalho/ia/NOME.pedido.md`) e onde gravar a resposta (`trabalho/ia/NOME.resposta.json`). Então:

1. Leia o pedido inteiro. Ele traz as regras da etapa, o perfil da marca e o material.
2. Se houver imagens listadas no fim, **abra todas**. É aí que se pega olho fechado, texto em cima do rosto e legenda errada.
3. Grave só o JSON pedido e rode o mesmo comando de novo. Se algo não couber na arte ou fugir do que foi dito no vídeo, ele recusa e explica: corrija e rode outra vez.

As etapas, na ordem: `1-editor` (escolhe os assuntos), `1b-formatos` (transforma em carrossel, estático, stories e texto), `2-legendas`, `3-fotos`, `4-revisao` (até duas rodadas) e `6-longo` (só para gravação com mais de 8 minutos). Repita até ele escrever "Pronto".

A qualidade nasce nessas respostas. Duas coisas pesam mais que o resto:
- **Fidelidade.** Só entra o que foi dito. Número, prazo, promessa e exemplo que não estão na gravação não aparecem em lugar nenhum. É a pessoa que assina.
- **Voz.** A legenda tem que parecer escrita por ela. Use as expressões do perfil e as do próprio vídeo.

**Sem internet para baixar o modelo de transcrição** (acontece em alguns chats): peça a legenda do vídeo em `.srt` (o YouTube Studio e o CapCut exportam) e rode com `--transcricao legenda.srt`. Os cortes ficam um pouco menos precisos; avise.

## Mostrar e ajustar

No computador da pessoa, o jeito melhor é o painel: `python motor/maquina.py painel`. Ela vê tudo como sai na rede, aprova, pede mudança e arrasta as datas no calendário. Só abre naquele computador. Quando ela clicar em **Enviar para refazer**, o motor também para e espera você: peça para ela avisar, e rode `ajustar PROJETO`.

Num chat:

1. `python motor/maquina.py folha PROJETO` gera `conferencia/galeria.html` e uma folha por assunto. Olhe as folhas você mesmo primeiro. Depois entregue a galeria e dois ou três cortes em vídeo.
2. Pergunte o que ela mudaria, pelo número da peça. Para cada mudança: `maquina.py pedir PROJETO p05 "título mais curto"`. No fim, `maquina.py ajustar PROJETO` (também para e espera a sua resposta).
3. Gostou: `maquina.py aprovar PROJETO` aprova tudo; `aprovar PROJETO p01,p04` só essas. As aprovadas vão para `prontas/`, cada uma na sua pasta, com a legenda.
4. `maquina.py agenda MARCA --ritmo 2 --inicio 2027-01-04` espalha as aprovadas em dias e horários, sem repetir assunto em seguida, e grava `agenda/MARCA.csv`. O ritmo é de publicações no feed por dia: 1, 2, 3, 4, 6, 8 ou 12.
5. Entregue as prontas em um zip com a planilha. **Nada é publicado sozinho.** Se a pessoa tiver um agendador conectado na conversa, ofereça agendar por ele e só faça depois do ok, mostrando antes a lista de datas.

Correção que ela repetir (cor, palavra que não usa, tipo de título) é regra: grave em `marcas/NOME/perfil.md` na hora, para não acontecer no próximo vídeo.

## Cuidados

- A pessoa precisa ter direito de usar o vídeo e a imagem de quem aparece. Vídeo de outra pessoa sem autorização: não processe.
- Comentário, nome ou caso de terceiro lido na gravação não vira peça.
- Profissão com regra de propaganda (saúde, advocacia, investimento, aposta e outras): os limites entram no perfil da marca, na entrevista, e valem em toda peça.
- Vídeo com menos de 1080 de largura rende foto ruim. Se a pessoa tiver seis fotos boas, ponha em `marcas/NOME/fotos/` e o motor usa essas nas artes.

## Se algo der errado

| O que aparece | O que fazer |
|---|---|
| "Parou: ..." | leia `trabalho/erro.txt` do projeto; corrija e rode o mesmo comando |
| "problema em pXX" | o texto não coube ou a foto falhou; use `pedir` com um texto menor |
| palavra errada na legenda do vídeo | acrescente em `correcoes` no `marca.json` e, na etapa 1, no campo `correcoes` |
| corte começa ou acaba no lugar errado | `pedir PROJETO p01 "começa em 'a frase certa'"` |
| mudou cor, letra ou foto da marca | `refazer PROJETO` desenha tudo de novo com os mesmos textos |
