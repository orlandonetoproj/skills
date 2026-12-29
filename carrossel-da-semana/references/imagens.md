# Fotos e imagens

O carrossel fica bom só com letra e cor. Imagem entra quando prova ou mostra algo, não para enfeitar.

**Ordem de preferência**
1. Foto real da pessoa, do produto, do lugar ou do trabalho. Nada gerado ganha de uma foto verdadeira de celular.
2. Print real: conversa, planilha, avaliação, sistema. Cubra nome, telefone, rosto e documento de outras pessoas antes de usar, e confira ampliando.
3. Imagem gerada por IA, para cena que ninguém tem foto.
4. Só letra. É melhor do que banco de imagem com gente sorrindo para o notebook.

**Se for foto**
- Ponha em `posts/<post>/fotos/` e use o nome em `"foto"`. Pelo menos 1080 px de largura.
- O texto fica na parte de baixo e a foto na de cima. Rosto coberto? Mude o `foco` ("50% 20%" mostra mais o topo da foto; "50% 70%" mostra mais a base). `"cheia": true` usa a foto no slide inteiro, para paisagem ou produto que vai até embaixo.
- Rosto de cliente, funcionário ou criança só com autorização. Na dúvida, não use.

**Papel recortado (você mesmo desenha, sem gerador)**
Escreva `posts/<post>/papel.js` e rode `python3 scripts/papel.py posts/<post>/papel.js`. Sai uma imagem por cena em `fotos/`, para usar em slides `cena`.

```js
cenas = {
  s1: { fundo: '#f7c3bd', desenho: () => folha(540, 980, 420, 180, -14, '#2c7a55', { corte: 3 }) + vaso(540, 1000, 420, 330, '#dd5a3e') + gota(200, 800, 38, '#2b8a9c') }
};
```

- Ajudantes em `assets/papel.html`: `folha`, `vaso`, `gota`, `onda`, `papel(peças)` para qualquer forma, `peca(caminho, cor)`, `tom(cor, ±0 a 1)` para clarear ou escurecer. Quem vem depois fica por cima e faz sombra.
- Quadro de 1080 x 1440. Nada importante acima de 480: ali vai o título.
- Quatro ou cinco cores no post inteiro, fundo liso. Uma ideia por cena, objeto grande.
- Objeto que sai pela borda de baixo pede `"pousa": true` no slide.

**Se for gerar imagem (3D, massinha, cena com personagem)**
Você não precisa gerar aqui. Escreva um pedido para a ferramenta que a pessoa usa, um por slide, pedindo imagens separadas e não uma montagem:
- o que está acontecendo, com quem, em que plano (perto, meio corpo, inteiro)
- estilo descrito em palavras (luz, material, cores da marca), igual em todos os slides, para parecer uma série
- para slide `cena`: fundo liso e o **terço de cima livre** para o título; para slide `foto`: espaço livre embaixo. Nada de texto, logo ou marca dentro da imagem
- proporção 3:4

Quando ela mandar de volta, amplie e confira: mão com dedo a mais, objeto que atravessa outro, letra inventada, pessoa que muda de um slide para o outro. Reprovou, peça de novo. Uma imagem estranha derruba o post inteiro.

Não gere pessoa real, famoso, personagem de filme nem logo dos outros. Não apresente imagem gerada como se fosse foto do trabalho, resultado ou cliente.
