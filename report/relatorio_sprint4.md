::capa Sprint 4 – Refinamento, Otimizações Finais e Documentação | Visão Computacional · Challenge Forzy;Leitura automática de placas de motores industriais | Arthur Baptista dos Santos – RM 565346;João Pedro de Moura Dutra Franco – RM 561738;Nelson Félix Neto – RM 565603 | 2º semestre de 2026

# Sumário

1. Histórico do projeto
2. Erros encontrados na Sprint 3
3. Melhorias aplicadas na Sprint 4
4. Resultados: antes x depois
5. Manual de uso
6. Limitações e próximos passos
7. Conclusão

# 1. Histórico do projeto

| Sprint | O que fizemos | Resultado principal |
|---|---|---|
| 1 | Pipeline YOLOv8 + OCR para achar e ler a placa do motor numa cena | **0% de acurácia** na leitura dos campos: o gargalo era o OCR |
| 2 | Digital Twin com cadastro de ativos; EasyOCR testado em 3 placas feitas à mão | Parecia "suficiente", mas o teste era pequeno demais |
| 3 | Benchmark controlado: **30 placas** (10 fáceis, 10 médias e 10 difíceis) com gabarito, comparando Tesseract, EasyOCR e um modelo multimodal (GPT-4o-mini com visão) | Multimodal 78,0%, Tesseract 45,7% e EasyOCR 24,0% (Exact Match em 300 campos) |
| **4** | **Melhorias pontuais** baseadas nos erros da Sprint 3, mais a documentação final | **Tesseract: de 43,3% para 62,7%** (ver seção 4) |

O objetivo é ler os 10 campos da placa: fabricante, modelo, número de série, tensão, corrente, potência, frequência, grau IP, data de fabricação e código do equipamento. Com eles, o ativo é cadastrado sozinho no Digital Twin da Forzy.

# 2. Erros encontrados na Sprint 3

A análise de erro da Sprint 3 (`results/sprint3_original/error_analysis.csv`, seção 6 do relatório da Sprint 3) mostrou três coisas:

1. **No Tesseract, de 89% a 100% dos erros eram campo vazio**, não um caractere trocado. O OCR lia a placa inteira como um texto corrido e, nas placas médias e difíceis, perdia a barra, o ponto decimal e a ordem das informações. Exemplo: a corrente `45.2/26.1 A` saía como `"45226414"`. A regex não conseguia recuperar nada.
2. **Mexer só no parser não adiantou.** Deixar a regex mais tolerante deu exatamente a mesma acurácia. O problema estava **antes** do parser: na imagem e no OCR.
3. **O multimodal errava principalmente nas placas difíceis (34%),** e quase sempre deixando o campo vazio. Ou seja, ele "admitia que não leu", em vez de inventar um valor.

As placas médias e difíceis têm inclinação (perspectiva de 10° a 40°), sombra, reflexo, sujeira e baixa resolução.

\pagebreak

# 3. Melhorias aplicadas na Sprint 4

Todas as mudanças são **incrementais**: não trocamos de modelo nem criamos funcionalidade nova. O código novo está em `src/methods/tesseract_v2.py` e `src/methods/validacao.py`.

| # | Melhoria | Erro da Sprint 3 que ela ataca | Onde |
|---|---|---|---|
| 1 | **Retificação da placa:** detectar a borda (Canny + maior quadrilátero) e corrigir a perspectiva | Texto inclinado desalinhava as linhas do OCR | `retificar()` |
| 2 | **Normalização de iluminação:** correção gama nas imagens escuras + CLAHE | Placas subexpostas ou com sombra | `iluminacao()` |
| 3 | **OCR por célula:** a placa segue um layout padrão (cabeçalho + grade 2 × 5), então cada valor é lido sozinho (Tesseract PSM 7, uma linha) e já fica associado ao campo certo | O texto corrido misturava os campos, e a regex não achava nada | `ler_celula()` |
| 4 | **Lista de caracteres permitidos por campo** (por exemplo, só `0-9 / V` na tensão) | Letras lidas no lugar de números | `WL` |
| 5 | **Várias binarizações por célula** (Otsu, adaptativa e divisão pelo fundo para tirar sombra e reflexo). Fica a primeira leitura que passa na validação | Uma só binarização não servia para todos os tipos de degradação | `_variantes()` |
| 6 | **Validação lógica pós-OCR:** formato de cada campo; correção O→0, I→1, S→5; potência da série IEC; par de tensão usual; razão corrente ≈ √3; **ano consistente** entre SN, EQ e data | Valores fora do padrão eram aceitos, e erros de um caractere passavam | `validacao.py` |

Os catálogos de validação (potências IEC 60072 e tensões usuais) são **maiores e independentes** das listas que geraram as placas de teste. Assim a validação não "cola" do gabarito.

![Exemplo de placa média com sombra e inclinação: original x retificada, com as células lidas](../evidencias/sprint4/preprocessamento_medium_04.png)

![Placa difícil (reflexo, óleo, 25° e resolução média): o pré-processamento ajuda, mas parte do texto continua ilegível](../evidencias/sprint4/preprocessamento_hard_00.png)

\pagebreak

# 4. Resultados: antes x depois

Mesmo conjunto de teste da Sprint 3 (30 imagens × 10 campos = 300 avaliações) e mesma métrica (Exact Match). Rodamos o Tesseract da Sprint 3 de novo nesta máquina e deu **43,3%**, um pouco abaixo dos 45,7% originais, porque a versão do Tesseract é outra (5.3 em vez de 5.4). Para a comparação ser justa, usamos **43,3%** como ponto de partida.

| Cenário | Exact Match | Fácil | Médio | Difícil | Precisão* | Campos vazios |
|---|---|---|---|---|---|---|
| Tesseract – Sprint 3 (re-executado) | 43,3% | 98% | 30% | 2% | 98,5% | 56,0% |
| Tesseract – Sprint 3 + só a validação | 43,3% | 98% | 30% | 2% | 99,2% | 56,3% |
| **Tesseract v2 – Sprint 4** | **62,7%** | **100%** | **73%** | **15%** | 95,9% | 34,7% |
| Multimodal – Sprint 3 | 78,0% | 100% | 100% | 34% | 95,9% | 18,7% |
| Multimodal – Sprint 3 + validação | 78,0% | 100% | 100% | 34% | 95,9% | 18,7% |

\*Precisão = dos campos que o método preencheu, quantos estão certos.

![Exact Match por dificuldade: Sprint 3 x Sprint 4](../evidencias/sprint4/comparativo_sprint3_x_sprint4.png)

| Campo | Tesseract S3 | **Tesseract S4** | Multimodal |
|---|---|---|---|
| fabricante | 60,0 | **73,3** | 90,0 |
| modelo | 46,7 | **66,7** | 76,7 |
| num_serie | 46,7 | **60,0** | 66,7 |
| tensao | 33,3 | **63,3** | 80,0 |
| corrente | 30,0 | **50,0** | 73,3 |
| potencia | 36,7 | **80,0** | 80,0 |
| frequencia | 53,3 | **60,0** | 80,0 |
| grau_ip | 40,0 | **50,0** | 86,7 |
| data_fab | 43,3 | **63,3** | 73,3 |
| cod_equipamento | 43,3 | **60,0** | 73,3 |

**O que os números mostram:**

- **O ganho veio do pré-processamento e do OCR por célula** (+19,4 pontos). As placas médias foram de 30% para 73%. A validação sozinha não muda a acurácia, o que confirma de novo o diagnóstico da Sprint 3: o problema estava na imagem, não no parser.
- **A validação serve como filtro de qualidade.** No Tesseract antigo ela barrou leituras erradas e subiu a precisão de 98,5% para 99,2%. No multimodal não mudou nada, porque os erros dele são campos vazios, e não valores com formato errado.
- **Melhoramos todos os 10 campos.** A potência agora empata com o multimodal (80%).
- **Trade-offs:** a precisão do Tesseract v2 caiu um pouco (de 98,5% para 95,9%), porque agora ele tenta ler muito mais campos. O tempo também subiu, de cerca de 2,5 s para cerca de 8,5 s por placa, por causa das 5 binarizações em 9 células. Para um cadastro (uma placa por vez), isso continua aceitável.
- **As placas difíceis continuam sendo o limite** (15% no Tesseract e 34% no multimodal). Em várias delas o texto fica ilegível até para uma pessoa.

**Testes automáticos:** são 21 testes com pytest, todos passando. Eles incluem os 4 testes novos de `tests/test_validacao.py`.

# 5. Manual de uso

```
pip install -r requirements.txt          # + Tesseract instalado no sistema (por, eng)
python -m src.dataset_gen                # (opcional) regera as 30 placas e o gabarito
python -m src.run_benchmark tesseract_v2 # versao Sprint 4 (offline, sem custo)
python -m src.run_benchmark tesseract    # versao Sprint 3, para comparar
python -m src.run_benchmark openai_multimodal   # precisa de OPENAI_API_KEY no .env
python -m src.evaluation.sprint4_compare # gera results/metrics/sprint4_*.csv
python -m pytest -q tests                # testes automaticos
```

**Usar em uma placa nova (no código):**

```
from pathlib import Path
from src.methods.tesseract_v2 import extrair_campos
r = extrair_campos(Path("minha_placa.png"), "placa_01")
print(r.campos)   # campo vazio = nao foi possivel ler com seguranca -> revisar manualmente
```

**Como ler o resultado:** um campo vazio quer dizer "não consegui ler com segurança". A ideia é a pessoa revisar esse campo antes de gravar no cadastro do ativo, em vez de gravar um dado errado.

# 6. Limitações e próximos passos

| Limitação | Por quê | Próximo passo |
|---|---|---|
| O OCR por célula depende do **layout padrão** da placa | Usamos a grade conhecida do catálogo | Achar as células pelas linhas da tabela (morfologia) ou usar um detector de campos |
| O conjunto de teste é **sintético** | Não tínhamos fotos reais de placas | Piloto com 30 a 50 fotos reais da bancada Forzy |
| O multimodal **não foi re-executado** pela API | Não tínhamos chave nem orçamento nesta sprint; a validação foi aplicada às respostas salvas na Sprint 3 | Testar o prompt com as regras de validação + `gpt-4o` e medir o custo por placa |
| As placas difíceis continuam ruins | A informação some da imagem | Super-resolução, ou pedir uma nova foto quando a confiança for baixa |
| O tempo por placa triplicou | 5 variantes × 9 células | Parar na primeira leitura válida (já faz isso) e rodar as células em paralelo |

**Recomendação para produção:** usar o **multimodal como leitor principal**, o **Tesseract v2 como opção offline e sem custo** (para quando não houver internet) e a **validação pós-OCR nos dois**, mandando para revisão humana qualquer campo vazio.

# 7. Conclusão

Com melhorias pequenas e focadas no erro que a Sprint 3 tinha medido, a leitura com Tesseract foi de **43,3% para 62,7%**, e nas placas médias de **30% para 73%**. Tudo roda localmente e sem custo. O protótipo está documentado, testado (21 testes) e pronto para a apresentação. O que ainda falta para produção é validar com fotos reais e resolver as placas muito degradadas.
