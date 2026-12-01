"""Testes da validacao pos-OCR (Sprint 4)."""
from src.methods.validacao import normalizar_campo, valido, validar


def test_confusao_de_letras_em_numeros():
    assert normalizar_campo("num_serie", "SN-2O2O-42O98") == "SN-2020-42098"
    assert normalizar_campo("data_fab", "O2/2O2O") == "02/2020"


def test_formatos_e_catalogos():
    assert valido("potencia", "7.5 kW") and not valido("potencia", "5 kW")   # 5 kW nao e potencia IEC
    assert valido("tensao", "220/380 V") and not valido("tensao", "127/200 V")
    assert valido("corrente", "45.2/26.1 A") and not valido("corrente", "45.2/126.1 A")  # razao ~ raiz(3)
    assert not valido("grau_ip", "IP77")


def test_consistencia_do_ano_corrige_campo_divergente():
    c = validar({"num_serie": "SN-2020-42098", "cod_equipamento": "EQ-2020-7912", "data_fab": "02/2026"})
    assert c["data_fab"] == "02/2020"


def test_invalido_vira_vazio():
    assert validar({"grau_ip": "IP7"})["grau_ip"] == ""
