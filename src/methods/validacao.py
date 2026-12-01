"""Sprint 4 - validacao logica pos-OCR.

Regras de dominio aplicadas DEPOIS da leitura (qualquer abordagem):
1. formato de cada campo (regex estrita); valor fora do formato vira vazio
   ("nao li" e melhor que gravar dado errado no cadastro);
2. correcao de confusoes classicas de OCR em campos numericos
   (O->0, I/l->1, S->5, B->8, Z->2);
3. consistencia do ano: numero de serie (SN-AAAA-...), codigo do equipamento
   (EQ-AAAA-...) e data de fabricacao (MM/AAAA) trazem o mesmo ano de fabricacao
   no catalogo de placas usado. Se 2 dos 3 concordam, o 3o e corrigido/preenchido
   so no trecho do ano.
"""
import re
from collections import Counter

_CONFUSAO_NUM = str.maketrans({"O": "0", "o": "0", "Q": "0", "D": "0", "I": "1", "l": "1", "|": "1",
                               "i": "1", "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2", "G": "6"})

FORMATOS = {
    "num_serie": re.compile(r"^SN-(19|20)\d{2}-\d{5}$"),
    "cod_equipamento": re.compile(r"^EQ-(19|20)\d{2}-\d{4}$"),
    "tensao": re.compile(r"^\d{3}/\d{3} V$"),
    "corrente": re.compile(r"^\d{1,3}\.\d/\d{1,3}\.\d A$"),
    "potencia": re.compile(r"^\d{1,3}(\.\d)? kW$"),
    "frequencia": re.compile(r"^(50|60) Hz$"),
    "grau_ip": re.compile(r"^IP[2-6][0-9]$"),
    "data_fab": re.compile(r"^(0[1-9]|1[0-2])/(19|20)\d{2}$"),
}


def so_digitos(txt: str) -> str:
    return re.sub(r"\D", "", (txt or "").translate(_CONFUSAO_NUM))


def normalizar_campo(campo: str, bruto: str) -> str:
    """Converte a leitura crua de UMA celula no formato canonico do campo."""
    t = (bruto or "").strip()
    if not t:
        return ""
    if campo in ("num_serie", "cod_equipamento"):
        t = re.sub(r"^\s*[A-Za-z]{1,2}\s*-?", "", t)   # tira o prefixo SN/EQ antes de converter letras
        d = so_digitos(t)
        n = 5 if campo == "num_serie" else 4
        if len(d) == 4 + n:
            return f"{'SN' if campo == 'num_serie' else 'EQ'}-{d[:4]}-{d[4:]}"
        return ""
    if campo == "tensao":
        d = so_digitos(t.split("V")[0] if "V" in t else t)
        return f"{d[:3]}/{d[3:6]} V" if len(d) == 6 else ""
    if campo == "corrente":
        tt = t.translate(_CONFUSAO_NUM).replace(",", ".")
        nums = re.findall(r"\d{1,3}\.\d", tt)
        if len(nums) >= 2:
            return f"{nums[0]}/{nums[1]} A"
        d = so_digitos(t.split("A")[0] if "A" in t else t)
        return ""
    if campo == "potencia":
        tt = t.translate(_CONFUSAO_NUM).replace(",", ".")
        m = re.search(r"\d{1,3}(\.\d)?", tt)
        return f"{m.group(0)} kW" if m else ""
    if campo == "frequencia":
        d = so_digitos(t)
        return f"{d[:2]} Hz" if d[:2] in ("50", "60") else ""
    if campo == "grau_ip":
        d = so_digitos(re.sub(r"^\s*[IiLl1|]\s*[Pp]", "", t))
        return f"IP{d[:2]}" if len(d) >= 2 else ""
    if campo == "data_fab":
        d = so_digitos(t)
        return f"{d[:2]}/{d[2:6]}" if len(d) == 6 else ""
    return t


# Catalogos de valores normalizados (independentes do gerador de teste):
# potencias da serie IEC 60072 (kW) e pares de tensao usuais no Brasil/IEC 60038.
POTENCIAS_IEC = {0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3, 4, 5.5, 7.5, 11, 15, 18.5, 22, 30, 37, 45,
                 55, 75, 90, 110, 132, 160, 200, 250, 315}
TENSOES_USUAIS = {"127/220", "220/380", "380/660", "440/760", "230/400", "400/690", "254/440", "208/360"}


def valido(campo: str, valor: str) -> bool:
    f = FORMATOS.get(campo)
    if not valor or (f is not None and not f.match(valor)):
        return False
    if campo == "potencia":
        return float(valor.split()[0]) in POTENCIAS_IEC
    if campo == "tensao":
        return valor.split()[0] in TENSOES_USUAIS
    if campo == "corrente":                       # I(menor tensao)/I(maior tensao) ~ raiz(3)
        a, b = [float(x) for x in valor.split()[0].split("/")]
        return b > 0 and 1.6 <= a / b <= 1.85
    return True


def consistencia_ano(campos: dict) -> dict:
    """Usa o ano repetido em SN / EQ / data_fab para corrigir o campo divergente."""
    anos = {}
    if valido("num_serie", campos.get("num_serie", "")): anos["num_serie"] = campos["num_serie"][3:7]
    if valido("cod_equipamento", campos.get("cod_equipamento", "")): anos["cod_equipamento"] = campos["cod_equipamento"][3:7]
    if valido("data_fab", campos.get("data_fab", "")): anos["data_fab"] = campos["data_fab"][3:7]
    if len(anos) < 2:
        return campos
    ano, freq = Counter(anos.values()).most_common(1)[0]
    if freq < 2:
        return campos
    out = dict(campos)
    for k, a in anos.items():
        if a != ano:
            if k == "data_fab":
                out[k] = out[k][:3] + ano
            else:
                out[k] = out[k][:3] + ano + out[k][7:]
    return out


def validar(campos: dict) -> dict:
    """Aplica formato + consistencia. Campo invalido vira vazio (recusa)."""
    out = {k: (v if valido(k, v) else "") for k, v in (campos or {}).items()}
    return consistencia_ano(out)
