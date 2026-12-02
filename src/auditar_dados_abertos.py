#!/usr/bin/env python3
"""Auditoria de dados abertos de instituições federais de ensino (autônomo).

Para cada (instituição, coleção) coleta indicadores de disponibilidade, atualidade,
volume, completude e interoperabilidade, e grava uma linha em um CSV.
A lista de alvos (64 instituições, 121 coleções) e o dicionário de mapeamento de
colunas estão embutidos neste arquivo; não depende do config.py do dbacademic-etl.

Dependências: pip install pandas requests openpyxl odfpy

Uso:
    python auditar_dados_abertos.py --saida auditoria_2026-11-30.csv
    python auditar_dados_abertos.py --dry-run
    python auditar_dados_abertos.py --filtro ufma,ufpe --colecoes docentes,cursos
    python auditar_dados_abertos.py --alvos meus_alvos.json   # substitui a lista embutida

Formato do --alvos (JSON):
    {"instituicoes": {"sigla": {"consumer": "CkanConsumer" | "FileConsumer",
                                "main_url": "https://...",
                                "colecoes": {"docentes": {"resource_id": "..."}        # CKAN
                                             "cursos":   {"resource": "caminho/arq.csv",
                                                          "data_type": "csv", "sep": ";",
                                                          "encoding": "ISO-8859-1"}}}},
     "mapeamento": {...}}   # opcional

Rode em dias diferentes antes de classificar um portal como "fora do ar".
"""
import argparse
import csv
import io
import json
import socket
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

MAX_BYTES = 20 * 1024 * 1024  # limite de download por arquivo
MAX_SEGUNDOS_DOWNLOAD = 120  # limite de tempo total por arquivo (servidores lentos enviam aos poucos)
HEADERS = {"User-Agent": "LambdaGeo-dados-abertos-audit/0.1"}


# --------------------------------------------------------------------------------------
# DADOS EMBUTIDOS (extraídos do dags/config.py do repositório LambdaGeo/dbacademic-etl)
# --------------------------------------------------------------------------------------
# Campos canônicos e seus nomes alternativos de coluna (heterogeneidade entre portais).
MAPEAMENTO = {'docentes': {'nome': ['nome',
                       'servidor',
                       'nome_servidor',
                       'nome_do_servidor',
                       'nome_do_docente',
                       'nome_funcionario',
                       'nomeservidor',
                       'nome_oficial',
                       'nome_contratado'],
              'id': ['siape',
                     'matricula',
                     'matrícula',
                     'Matricula',
                     '_id',
                     'id',
                     'vinculo_servidor',
                     'codigoservidor'],
              'matricula': ['matrícula',
                            'siape',
                            'matricula',
                            'vinculo_servidor',
                            'codigoservidor',
                            'id',
                            '_id'],
              'sexo': ['sexo', 'Sexo'],
              'formacao': ['formacao',
                           'escolaridade',
                           'titulacaoservidor',
                           'escolaridade',
                           'nivel_escolaridade',
                           'titulacao'],
              'nome_lotacao': ['orgao_de_lotacao_(siape)',
                               'setor_lotacao',
                               'campus_lotacao_siape',
                               'campus',
                               'setor_siape',
                               'setor_suape'],
              'email': ['email']},
 'discentes': {'nome': ['nome',
                        'nome_discente',
                        'co_matricula',
                        'cod_pessoa',
                        'id_nome',
                        'nome_do_aluno',
                        'cd_discente',
                        'nome_aluno',
                        'id_pessoa',
                        'codigoestudante'],
               'id': ['ra', 'matricula', 'matrícula', 'co_matricula', 'cod_matricula', '_id', 'id'],
               'matricula': ['ra', 'matricula', 'matrícula', 'co_matricula', 'cod_matricula', '_id', 'id'],
               'sexo': ['sexo', 'sg_sexo', 'genero'],
               'data_ingresso': ['data_inicio', 'dt_data_inicio'],
               'codigo_curso': ['id_curso', 'co_curso'],
               'nome_curso': ['curso', 'nm_curso', 'nome_curso']},
 'cursos': {'nome': ['nome',
                     'nome_curso',
                     'nome_do_curso',
                     'curso',
                     'descricao',
                     'nm_curso',
                     'nome-do-curso',
                     'fullname',
                     'nome_de_curso',
                     'nome_curso_diploma',
                     'nome_unidade'],
            'id': ['CO_CURSO',
                   'co_curso',
                   'id',
                   'id_curso',
                   'idcurso',
                   'i_n_e_p',
                   '_id',
                   'codigo',
                   'co_curso',
                   'cod_curso',
                   'codigo_do_curso',
                   'codigo_de_curso'],
            'codigo': ['CO_CURSO',
                       'co_curso',
                       'id',
                       'id_curso',
                       'idcurso',
                       'i_n_e_p',
                       '_id',
                       'codigo',
                       'co_curso',
                       'cod_curso',
                       'codigo_do_curso',
                       'codigo_de_curso'],
            'codigo_unidade': ['id_unidade_responsavel']},
 'unidades': {'nome': ['nome_unidade'], 'id': ['id_unidade'], 'codigo': ['id_unidade']}}

# Alvos: sigla -> consumer, URL base e coleções (resource_id no CKAN; caminho do arquivo nos demais).
INSTITUICOES = {'ufrn': {'consumer': 'CkanConsumer',
          'main_url': 'https://dados.ufrn.br',
          'colecoes': {'docentes': {'resource_id': '6a8e5461-e748-45c6-aac6-432188d88dde'},
                       'discentes': {'resource_id': 'a55aef81-e094-4267-8643-f283524e3dd7'},
                       'cursos': {'resource_id': 'a10bc434-9a2d-491a-ae8c-41cf643c35bc'},
                       'unidades': {'resource_id': '3f2e4e32-ef1a-4396-8037-cbc22a89d97f'}}},
 'ufca': {'consumer': 'CkanConsumer',
          'main_url': 'https://dados.ufca.edu.br',
          'colecoes': {'docentes': {'resource_id': '6b2dbca5-58f8-472e-bc6a-eb827e631873'},
                       'cursos': {'resource_id': '5f31e620-a366-42c9-a54c-96da666c93b7'}}},
 'ufpi': {'consumer': 'CkanConsumer',
          'main_url': 'https://dados.ufpi.br',
          'colecoes': {'docentes': {'resource_id': 'a34d7d7e-30af-41f0-81cf-cd10b6f078bd'},
                       'discentes': {'resource_id': 'cae87438-1bc2-40a5-93e5-d2faec76696f'},
                       'cursos': {'resource_id': '5e75981a-f647-49d2-95d6-ec6ddd60b0bb'}}},
 'ufcspa': {'consumer': 'CkanConsumer',
            'main_url': 'https://dados.ufcspa.edu.br',
            'colecoes': {'docentes': {'resource_id': '4286a4d5-9de7-4f88-bb37-f0f064415118',
                                      'query': "cargo.str.contains('PROFESSOR')"},
                         'cursos': {'resource_id': '6096d836-9160-43ae-bbbd-8712d4b202ca'}}},
 'unifesspa': {'consumer': 'CkanConsumer',
               'main_url': 'http://ckan.unifesspa.edu.br',
               'colecoes': {'docentes': {'resource_id': 'b013c8cf-67e7-4ec0-ae30-c280cbebc65e'},
                            'cursos': {'resource_id': '9ee93dc4-9398-43fc-91c4-1173b9378fed'}}},
 'ufv': {'consumer': 'CkanConsumer',
         'main_url': 'https://dados.ufv.br',
         'colecoes': {'docentes': {'resource_id': 'a949a903-9536-4d20-87e5-cca5c217771a',
                                   'query': "categoria.str.contains('Docente')"},
                      'discentes': {'resource_id': 'f7128b4a-07fb-4a87-ac5d-cd73cb82dfbe'},
                      'cursos': {'resource_id': 'e569f2e0-8ba0-4922-b715-9928980ae9f2'}}},
 'ufsj': {'consumer': 'CkanConsumer',
          'main_url': 'http://dados.ufsj.edu.br',
          'colecoes': {'docentes': {'resource_id': '8e2e35ed-e255-4894-b070-ad8857366faf'},
                       'cursos': {'resource_id': '15625dc7-acc2-45e8-9189-46e4362c013f'},
                       'unidades': {'resource_id': '916cf54f-b4d2-402b-affe-aa7b156dd5ef'}}},
 'ufms': {'consumer': 'CkanConsumer',
          'main_url': 'https://dadosabertos.ufms.br',
          'colecoes': {'docentes': {'resource_id': 'a8ca7f30-0824-489b-8c70-faddcbd74f53',
                                    'query': "cargo.str.contains('Professor do Magisterio Superior')"},
                       'cursos': {'resource_id': 'ae830b77-fc5c-47fa-9717-5eb9ff4b4e40'},
                       'discentes': {'resource_id': 'ebaa630c-848d-4df6-80bb-d87370e757b3'}}},
 'ufop': {'consumer': 'CkanConsumer',
          'main_url': 'http://dados.ufop.br',
          'colecoes': {'docentes': {'resource_id': '04e65338-1b7f-45b7-893b-05470d17dcad'}}},
 'ifgoiano': {'consumer': 'CkanConsumer',
              'main_url': 'https://dados.ifgoiano.edu.br',
              'colecoes': {'docentes': {'resource_id': 'ecd0ad77-2125-42c4-a8d0-c3fe012731dd'}}},
 'ifms': {'consumer': 'CkanConsumer',
          'main_url': 'http://dados.ifms.edu.br',
          'colecoes': {'docentes': {'resource_id': '4ccd20e6-703d-4682-a300-26a0e3788a4f',
                                    'query': "cargo_emprego.str.contains('PROF')"},
                       'discentes': {'resource_id': '7d7650fe-84a3-4927-8285-b1d48c766f6b'},
                       'cursos': {'resource_id': 'b1913941-fcd6-4216-882f-fc2a81121bcc'}}},
 'ufma': {'consumer': 'CkanConsumer',
          'main_url': 'https://dadosabertos.ufma.br',
          'colecoes': {'docentes': {'resource_id': '55a2d103-d73b-449e-85bc-655df7dfc45a'},
                       'cursos': {'resource_id': '1ec5679f-67b8-449d-8b10-dc955350ade4'}}},
 'ifap': {'consumer': 'CkanConsumer',
          'main_url': 'http://dados.ifap.edu.br',
          'colecoes': {'docentes': {'resource_id': 'f121d410-9bf1-446d-9304-c0822905b5b3',
                                    'query': "cargo.str.contains('PROFESSOR')"},
                       'cursos': {'resource_id': '13cd1c2e-4d92-403f-a355-7832a2287702'}}},
 'univasf': {'consumer': 'CkanConsumer',
             'main_url': 'http://dados.univasf.edu.br',
             'colecoes': {'docentes': {'resource_id': 'de111b8a-9b29-460e-acd3-7fda0ac62e41'}}},
 'ufvjm': {'consumer': 'CkanConsumer',
           'main_url': 'https://dados.ufvjm.edu.br',
           'colecoes': {'docentes': {'resource_id': '0b9aa08a-e251-43d0-959a-e08de3d71e5a'}}},
 'ufgd': {'consumer': 'CkanConsumer',
          'main_url': 'http://dadosabertos.ufgd.edu.br',
          'colecoes': {'docentes': {'resource_id': '2249c447-7ae3-440a-afca-aa8ac8bb0596'}}},
 'uffs': {'consumer': 'CkanConsumer',
          'main_url': 'https://dados.uffs.edu.br',
          'colecoes': {'docentes': {'resource_id': '1e801321-6e0b-4716-ba1d-ce79919e87da',
                                    'query': "cargo.str.contains('PROF')"},
                       'cursos': {'resource_id': '96ef79b5-a8d7-4aa6-b0ad-24607bb7eda5'}}},
 'unifei': {'consumer': 'CkanConsumer',
            'main_url': 'https://dados.unifei.edu.br',
            'colecoes': {'docentes': {'resource_id': '50024421-d377-4184-ac23-e7f0ee3ad2c1',
                                      'query': "cargo.str.contains('Professor')"},
                         'cursos': {'resource_id': '04e316c3-4278-41da-a299-980921a5a5fa'}}},
 'ufpel': {'consumer': 'CkanConsumer',
           'main_url': 'http://dados.ufpel.edu.br',
           'colecoes': {'docentes': {'resource_id': 'b63c24da-d96d-4ee2-bdaf-f7a8c37f0007',
                                     'query': "cargo.str.contains('Professor')"},
                        'cursos': {'resource_id': '335bed66-d18b-40e1-9ac1-0db6d4f50a99'}}},
 'ifsuldeminas': {'consumer': 'CkanConsumer',
                  'main_url': 'https://dados.ifsuldeminas.edu.br',
                  'colecoes': {'docentes': {'resource_id': '7db2014f-577f-4ec3-a6ab-2c7da2015f8b'},
                               'cursos': {'resource_id': 'f3ebccba-3a38-4bf2-9b0f-80096f79a2a2'},
                               'discentes': {'resource_id': '0dab4d92-316a-4b97-8e93-1c8ab0a26b25'}}},
 'ufsb': {'consumer': 'CkanConsumer',
          'main_url': 'http://dadosabertos.ufsb.edu.br',
          'colecoes': {'cursos': {'resource_id': 'c723411f-7156-4a46-8769-425a8e60c2b9'},
                       'discentes': {'resource_id': '9572074b-ce46-4d9b-8a4b-f8ddc7507ac3'}}},
 'unilab': {'consumer': 'CkanConsumer',
            'main_url': 'http://dadosabertos.unilab.edu.br',
            'colecoes': {'docentes': {'resource_id': 'd3a942b0-a579-4645-b559-6e97d0dc4a70'},
                         'cursos': {'resource_id': '570a4151-95a6-44bc-9129-170a792fb314'}}},
 'ufpe': {'consumer': 'CkanConsumer',
          'main_url': 'https://dados.ufpe.br',
          'colecoes': {'docentes': {'resource_id': 'a5729061-f9ee-4d44-92ea-61e3c7722fc0'},
                       'cursos': {'resource_id': '29bc7c28-0c74-46ac-8151-d9e39245f7ff'},
                       'discentes': {'resource_id': '3ec70513-eca6-453d-95d1-fde1f1972a11'}}},
 'ufersa': {'consumer': 'CkanConsumer',
            'main_url': 'https://dadosabertos.ufersa.edu.br',
            'colecoes': {'cursos': {'resource_id': '98e89cf8-4f36-451f-994a-29179c018ee0'}}},
 'ufscar': {'consumer': 'CkanConsumer',
            'main_url': 'https://dados.ufscar.br',
            'colecoes': {'docentes': {'resource_id': '8ffe29fe-415e-43d0-bb95-887e0b209cef',
                                      'query': "cargo.str.contains('Professor')"},
                         'cursos': {'resource_id': 'f6f03301-42c9-4d23-80c3-75b1582a8020'},
                         'discentes': {'resource_id': '50578feb-70c6-44ee-8425-a7b5b15c8bd5'}}},
 'utfpr': {'consumer': 'CkanConsumer',
           'main_url': 'http://dados.utfpr.edu.br',
           'colecoes': {'docentes': {'resource_id': '3475ec4b-c807-411f-a134-a07862eb403f',
                                     'query': "cargo.str.contains('Professor')"},
                        'cursos': {'resource_id': '270d0fce-380f-4db8-899f-cde38630af9b'},
                        'discentes': {'resource_id': 'fd63c8e9-2295-4ee8-9e09-aaad17dc508d'}}},
 'unila': {'consumer': 'CkanConsumer',
           'main_url': 'https://dados.unila.edu.br',
           'colecoes': {'cursos': {'resource_id': '8fb54233-582c-4604-90db-318a0aaf3d4a'},
                        'discentes': {'resource_id': '194dacdd-d152-41db-9c5b-7ed33d24e58a'}}},
 'ifal': {'consumer': 'CkanConsumer',
          'main_url': 'https://dadosabertos.ifal.edu.br',
          'colecoes': {'cursos': {'resource_id': 'b3dae945-84a4-488b-a350-207f6ed6f6a7'}}},
 'ifmt': {'consumer': 'CkanConsumer',
          'main_url': 'https://dados.ifmt.edu.br',
          'colecoes': {'docentes': {'resource_id': '68c912d6-95fe-42a2-b80e-c9dc3b200fa6',
                                    'query': "cargo_emprego.str.contains('PROF')"},
                       'cursos': {'resource_id': 'c631117e-075f-4a7e-b710-455ec79a21f3'},
                       'discentes': {'resource_id': '1535c8e2-f1c4-4dcf-9948-dc734522d040'}}},
 'ifpb': {'consumer': 'CkanConsumer',
          'main_url': 'https://dados.ifpb.edu.br',
          'colecoes': {'docentes': {'resource_id': 'c2406ee2-fa8f-4500-a44f-0ce8fb6bb1b7',
                                    'query': "cargo_emprego.str.contains('PROFESSOR')"},
                       'cursos': {'resource_id': 'd6314b94-1623-4aa6-9e73-cf2cbd227ac3'},
                       'discentes': {'resource_id': '29c2b593-ed14-4b73-b30c-d6135f072cf7'}}},
 'ifpi': {'consumer': 'CkanConsumer',
          'main_url': 'https://dados.ifpi.edu.br',
          'colecoes': {'docentes': {'resource_id': 'f69888cc-e9eb-4071-af64-37d5a6fdd881',
                                    'query': "cargo_classe.str.contains('CLASSE')"}}},
 'ifrn': {'consumer': 'CkanConsumer',
          'main_url': 'https://dados.ifrn.edu.br',
          'colecoes': {'docentes': {'resource_id': '9adf1491-9e7c-4950-ab02-d3e12af37ec2',
                                    'query': "cargo.str.contains('PROFESSOR')"},
                       'cursos': {'resource_id': '112c4b0c-7be8-498c-a37c-33bb72d814ea'},
                       'discentes': {'resource_id': '1b4b2637-08d0-443a-a807-d35719185f59'}}},
 'ifsudestemg': {'consumer': 'CkanConsumer',
                 'main_url': 'https://dados.ifsudestemg.edu.br',
                 'colecoes': {'docentes': {'resource_id': 'd73ae20f-e7de-4e88-a6fc-63a5ba8a92bd',
                                           'query': "cargo.str.contains('PROFESSOR')"},
                              'cursos': {'resource_id': '5407ff7a-9fed-4162-9ba6-aa7813bf8311'}}},
 'ifrj': {'consumer': 'FileConsumer',
          'main_url': 'https://portal.ifrj.edu.br',
          'colecoes': {'docentes': {'resource': 'sites/default/files/IFRJ/Acesso%20%C3%A0%20Informa%C3%A7%C3%A3o/planilha_dgp_-_docentes.ods',
                                    'data_type': 'ods'}}},
 'ifrr': {'consumer': 'FileConsumer',
          'main_url': 'https://dados.ifrr.edu.br',
          'colecoes': {'docentes': {'resource': 'dataset/6a324826-ae4f-4d54-9d93-a52c7e4ca359/resource/6ca0beae-bc12-47b7-84e5-eb82cd7f0730/download/professores-ebtt-ativos-maio2021.csv',
                                    'data_type': 'csv',
                                    'index_col': 'id'}}},
 'ifba': {'consumer': 'FileConsumer',
          'main_url': 'https://dadosabertos.ifba.edu.br',
          'colecoes': {'docentes': {'resource': 'dataset/2c022fcd-3e40-4b4f-8345-4c8878579127/resource/a58b30fe-8937-4db1-a479-9d7e8cc7deab/download/dados_docentes_junho_2021.csv',
                                    'data_type': 'csv'},
                       'cursos': {'resource': 'dataset/4f9103e2-a020-4e2e-91b0-6efd70978b95/resource/4e739636-cf95-4098-8220-b84ca6574fda/download/cursos-ofertados-de-graduacao.csv',
                                  'data_type': 'csv',
                                  'sep': ';',
                                  'encoding': 'ISO-8859-1',
                                  'index_col': 'id'}}},
 'ifpr': {'consumer': 'FileConsumer',
          'main_url': 'https://dadosabertos.ifpr.edu.br',
          'colecoes': {'docentes': {'resource': 'dataset/285aca65-0f60-4ddc-84fc-7d419c2e8e4b/resource/57a173d4-b262-4336-884e-6d0f835fddf3/download/quadro-de-pessoal-maio_2023.csv',
                                    'data_type': 'csv',
                                    'sep': ';',
                                    'encoding': 'ISO-8859-1'}}},
 'ifpe': {'consumer': 'FileConsumer',
          'main_url': 'https://dados.ifpe.edu.br',
          'colecoes': {'cursos': {'resource': 'dataset/72066ed6-ba79-4ac6-9589-5dcb5222aa21/resource/caf954ed-52dc-4a61-a2c8-282cf029ea64/download/cursos.csv',
                                  'data_type': 'csv'}}},
 'ifsp': {'consumer': 'FileConsumer',
          'main_url': 'https://drive.ifsp.edu.br',
          'colecoes': {'cursos': {'resource': 's/lGrKkADGzDX5UbK/download', 'data_type': 'csv'}}},
 'ifs': {'consumer': 'FileConsumer',
         'main_url': 'https://dados.ifs.edu.br',
         'colecoes': {'docentes': {'resource': 'dataset/42a5d734-3149-4ca7-889e-fb6a73f96a18/resource/630bbf3d-1170-47b1-bb59-7d2876563c24/download/servidores.csv',
                                   'data_type': 'csv',
                                   'query': "cargo.str.contains('PROF')"},
                      'cursos': {'resource': 'dataset/cc7b829b-54fc-4c24-91cd-915fa81f98c1/resource/bcc5a381-701b-48b4-958a-03c55ebbfdcd/download/catalago_cursos.csv',
                                 'data_type': 'csv'}}},
 'ifsul': {'consumer': 'FileConsumer',
           'main_url': 'http://www.ifsul.edu.br',
           'colecoes': {'docentes': {'resource': 'component/k2/item/download/31763_b4fb06462d5c4f8495dc6b764f426f08',
                                     'data_type': 'xls',
                                     'query': "cargo.str.contains('Prof')",
                                     'index_col': 'id'}}},
 'ifbaiano': {'consumer': 'FileConsumer',
              'main_url': 'https://ifbaiano.edu.br',
              'colecoes': {'docentes': {'resource': 'portal/wp-content/uploads/2021/09/Servidores-docentes.csv',
                                        'data_type': 'csv',
                                        'sep': ';',
                                        'index_col': 'id'},
                           'discentes': {'resource': 'portal/wp-content/uploads/2021/09/GRADUACAO_Cursos_estudantes_ciclo_unidade-PARA-PUBLICACAO.csv',
                                         'data_type': 'csv',
                                         'sep': ';',
                                         'encoding': 'ISO-8859-1',
                                         'index_col': 'id'},
                           'cursos': {'resource': 'portal/wp-content/uploads/2022/05/Cursos-2020.csv',
                                      'data_type': 'csv',
                                      'sep': ';',
                                      'encoding': 'ISO-8859-1',
                                      'index_col': 'id'}}},
 'ifce': {'consumer': 'FileConsumer',
          'main_url': 'https://ifce.edu.br',
          'colecoes': {'discentes': {'resource': 'dados-abertos-arquivos/matriculas/ifce-matriculas.csv/@@download/file/IFCE-MATRICULAS.csv',
                                     'data_type': 'csv'},
                       'cursos': {'resource': 'dados-abertos-arquivos/cursos/ifce-cursos.csv/@@download/file/IFCE-CURSOS.csv',
                                  'data_type': 'csv'}}},
 'ifes': {'consumer': 'FileConsumer',
          'main_url': 'https://www.ifes.edu.br',
          'colecoes': {'docentes': {'resource': 'images/stories/files/Acesso_a_informacao/PDA/LISTA-DE-SERVIDORES-DOCENTES-2023.csv',
                                    'data_type': 'csv',
                                    'index_col': 'id_nome',
                                    'encoding': 'ISO-8859-1'},
                       'discentes': {'resource': 'images/stories/files/Acesso_a_informacao/PDA/ALUNOS-DA-GRADUACAO-2023-1.csv',
                                     'data_type': 'csv',
                                     'index_col': 'id_nome',
                                     'encoding': 'ISO-8859-1'},
                       'cursos': {'resource': 'images/stories/files/Acesso_a_informacao/PDA/RELACAO-DE-CURSOS-DE-GRADUACAO_-_2021.csv',
                                  'data_type': 'csv',
                                  'sep': ';'}}},
 'ifmg': {'consumer': 'FileConsumer',
          'main_url': 'https://dadosabertos.ifmg.edu.br',
          'colecoes': {'cursos': {'resource': 'dataset/f427a896-9207-4db1-85bb-52d0610239d1/resource/9700ae7c-5b0d-4f89-8a19-939db7852267/download/conjunto-de-dados-cursos-ofertados.csv',
                                  'data_type': 'csv',
                                  'index_col': 'id'}}},
 'ifpa': {'consumer': 'FileConsumer',
          'main_url': 'https://pda.ifpa.edu.br',
          'colecoes': {'discentes': {'resource': 'dataset/e4d792c3-1c67-48f6-8dcb-220118cef95e/resource/ab3fcf16-c545-49b5-9c30-07fed589db6f/download/pda_dados_egressos_ifpa-jan2022.csv',
                                     'data_type': 'csv',
                                     'sep': ';',
                                     'encoding': 'ISO-8859-1',
                                     'index_col': 'id'}}},
 'ifro': {'consumer': 'FileConsumer',
          'main_url': 'https://dados.ifro.edu.br',
          'colecoes': {'docentes': {'resource': 'dataset/cefffa4b-b662-438f-b2fa-1ab9fa35471c/resource/41b84d9d-135a-47f2-80e5-9da63123073d/download/docentes_disciplina_de_ingresso.csv',
                                    'data_type': 'csv'},
                       'cursos': {'resource': 'dataset/1586db9e-b061-44ba-8377-4e82905e1b41/resource/05ed069f-b847-4d34-8dd0-21606d801a86/download/lista-de-cursos-2018.csv',
                                  'data_type': 'csv',
                                  'sep': ';',
                                  'encoding': 'ISO-8859-1'}}},
 'ufs': {'consumer': 'FileConsumer',
         'main_url': 'https://dados.ufs.br',
         'colecoes': {'docentes': {'resource': 'dataset/docentes/resource/doc-csv-docentes-da-ufs/download/doc-csv-docentes-da-ufs.csv',
                                   'data_type': 'csv'}}},
 'unb': {'consumer': 'FileConsumer',
         'main_url': 'http://dadosabertos.unb.br',
         'colecoes': {'cursos': {'resource': 'dataset/cbae3cab-650f-487e-b936-0a5576ff757b/resource/e7f3a9fe-70cd-4161-b3c3-8ea37d2a9985/download/cursos-de-graduao-03-2023.csv',
                                 'data_type': 'csv'}}},
 'ufg': {'consumer': 'FileConsumer',
         'main_url': 'https://dados.ufg.br',
         'colecoes': {'docentes': {'resource': 'dataset/c4d928ed-77e9-44c4-9c0d-77852b19c4c1/resource/b84f8ffb-aabd-4355-b41c-2d8843f579d9/download/da_servidores.csv',
                                   'data_type': 'csv'},
                      'cursos': {'resource': 'dataset/0d60fcf7-2bdb-41bd-86f4-327d6d91c34e/resource/c84060e7-920a-4072-8e14-fdfc45d37b9d/download/da_cursos_pos_graduacao.csv',
                                 'data_type': 'csv'},
                      'discentes': {'resource': 'dataset/6c3df25f-34ee-498a-8d79-4a071559b87e/resource/c2154e26-ea4b-4fcc-9c28-e03f28ea7851/download/da_discentes_stricto.csv',
                                    'data_type': 'csv'}}},
 'ufba': {'consumer': 'FileConsumer',
          'main_url': 'https://dados.ufba.br',
          'colecoes': {'docentes': {'resource': 'dataset/4ba39fb2-470d-45df-8e7c-be0faeb5c8a1/resource/e95d0d5e-e9f0-4821-915d-6b31a95d272e/download/docentes.csv',
                                    'data_type': 'csv',
                                    'sep': ';',
                                    'query': "cargo.str.contains('PROFESSOR')"},
                       'cursos': {'resource': 'dataset/bf507a53-2299-498c-a7f0-7e1e807aa149/resource/e9acf9fc-ce5b-449e-b639-207d93872888/download/cursos_pos.csv',
                                  'data_type': 'csv',
                                  'sep': ';',
                                  'index_col': 'id'}}},
 'ufpb': {'consumer': 'FileConsumer',
          'main_url': 'https://dadosabertos.ufpb.br',
          'colecoes': {'cursos': {'resource': 'dataset/1af8700e-9f5e-4672-8017-ea93a934bcaf/resource/93214e98-e5cc-4cc5-aa74-db0f31564138/download/ensino_graduacao_curso_20221008.csv',
                                  'data_type': 'csv',
                                  'index_col': 'id',
                                  'sep': ';'}}},
 'ufc': {'consumer': 'FileConsumer',
         'main_url': 'https://dados.ufc.br',
         'colecoes': {'docentes': {'resource': 'dataset/e24b8acd-ee61-4027-9b9e-ede00a7311bc/resource/75aec4c5-bfee-4692-94c6-0767c60c080b/download/estrutura_de_pessoal_6_2023.csv',
                                   'data_type': 'csv',
                                   'query': "cargo.str.contains('PROFESSOR')",
                                   'encoding': 'ISO-8859-1'},
                      'cursos': {'resource': 'dataset/d1cde4bc-593d-4bb7-a086-4386140761d2/resource/a00652cc-9b73-46ec-a6ae-821a549a7bde/download/cursosofertadosgraduacao_2018.csv',
                                 'data_type': 'csv',
                                 'index_col': 'id'}}},
 'ufob': {'consumer': 'FileConsumer',
          'main_url': 'https://ufob.edu.br',
          'colecoes': {'cursos': {'resource': 'acesso-a-informacao/dados-abertos/api/2018/cursos-de-graduacao-2018.csv',
                                  'data_type': 'csv',
                                  'index_col': 'id'}}},
 'ufrb': {'consumer': 'FileConsumer',
          'main_url': 'http://dados.ufrb.edu.br',
          'colecoes': {'cursos': {'resource': 'dataset/2c2db420-8130-41c6-bda5-a073d2d26826/resource/414affb0-87d8-4316-9b9a-f0e4f8a89c1e/download/cursosdetalhados.csv',
                                  'data_type': 'csv',
                                  'sep': ';'}}},
 'ufrpe': {'consumer': 'FileConsumer',
           'main_url': 'http://dados.ufrpe.br',
           'colecoes': {'cursos': {'resource': 'dataset/d9a5a8f5-365e-480b-8578-1d5395490662/resource/4fa5ff11-0b7c-45ae-b934-2a6b82118a27/download/cursos.csv',
                                   'data_type': 'csv',
                                   'index_col': 'id'}}},
 'ufra': {'consumer': 'FileConsumer',
          'main_url': 'http://dados.ufra.edu.br',
          'colecoes': {'docentes': {'resource': 'dataset/989c10bc-c2db-41ae-863a-e262760d8e6a/resource/af629a3e-c70c-452a-a1b0-617ec31a9cb5/download/servidores.csv',
                                    'data_type': 'csv',
                                    'sep': ';',
                                    'query': "cargo.str.contains('PROFESSOR')"}}},
 'unifesp': {'consumer': 'FileConsumer',
             'main_url': 'http://dadosabertos.unifesp.br',
             'colecoes': {'docentes': {'resource': 'dataset/ed21a3c9-e8b4-4821-b1a5-3b7444eb32eb/resource/0c0a4411-f256-43c4-9674-f2cd2a34d081/download/lista-servidores-exercicio-portal-transparencia.xls_20230602.xls',
                                       'data_type': 'xls'},
                          'cursos': {'resource': 'dataset/17d76964-13c9-4faa-b484-f4093706966c/resource/e545a42a-07be-42eb-bcc1-3f78d619b828/download/cursos_unifesp_20230330.xls',
                                     'data_type': 'xls'},
                          'discentes': {'resource': 'dataset/93b05220-e073-4b0f-bad3-3b3262f85597/resource/5eab3163-c19b-4403-a066-8f6a9371fd88/download/discente_ingressantes_2023_20230529.xls',
                                        'data_type': 'xls'}}},
 'ufu': {'consumer': 'FileConsumer',
         'main_url': 'https://dados.ufu.br',
         'colecoes': {'docentes': {'resource': 'node/342/download',
                                   'data_type': 'csv',
                                   'sep': ';',
                                   'index_col': 'id'}}},
 'ufabc': {'consumer': 'FileConsumer',
           'main_url': 'https://dados.ufabc.edu.br',
           'colecoes': {'docentes': {'resource': 'images/ufabc/sugepe/bases_sugepe/bd_sugepe03_2020.csv',
                                     'data_type': 'csv',
                                     'query': "cargo.str.contains('PROFESSOR')",
                                     'encoding': 'ISO-8859-1',
                                     'sep': ';',
                                     'index_col': 'id'}}},
 'ufes': {'consumer': 'FileConsumer',
          'main_url': 'https://dados.ufes.br',
          'colecoes': {'docentes': {'resource': 'dataset/3e0c2b10-259f-4cdf-acd2-78497f09d441/resource/8e0ab64a-f294-409b-b576-0f2d8398bc4d/download/docentes.csv',
                                    'data_type': 'csv',
                                    'index_col': 'id'},
                       'discentes': {'resource': 'dataset/37ba75f0-333d-475a-b60a-8b87ac7e2129/resource/2682595c-5ed9-48a7-bb79-01135dfe3681/download/alunos.csv',
                                     'data_type': 'csv',
                                     'index_col': 'id'}}},
 'unirio': {'consumer': 'FileConsumer',
            'main_url': 'http://dados.unirio.br',
            'colecoes': {'cursos': {'resource': 'dataset/bfc6f424-6137-4feb-9c4e-5512f8821415/resource/83d0d21f-63e1-4295-959a-1683e6a21937/download/cursosunirio2.csv',
                                    'data_type': 'csv'}}},
 'ufmt': {'consumer': 'FileConsumer',
          'main_url': 'https://sistemas.uftm.edu.br',
          'colecoes': {'docentes': {'resource': 'integrado/?to=RTZjcGZxTGFsSkFOOXRhSkpVdm5ELzBmWjZPUjNwZVNDdzA3NzFoRzcxenlYcG9nTDdyZ3YyT1QyanU0Y2pMYXk3Q21DTUMySS9PWXlYWklyM2NaellvRlVTRVVZeVhodnBGZ2RVQkw0VkJza3Y3b2VhV2NmVmZIN1I5VmFCNng3K1ZpV1BLMnNrZE84dmk3NW1YNGVRK0FHWTBOTEQzNXk3MmE5SVhRR2NwRmN0QWV2dVd0ZHI5Z00zVTQ3ZTNq&secret=uftm',
                                    'data_type': 'csv',
                                    'sep': ';'},
                       'cursos': {'resource': 'integrado/?to=RTZjcGZxTGFsSkFOOXRhSkpVdm5ELzBmWjZPUjNwZVNDdzA3NzFoRzcxenlYcG9nTDdyZ3YyT1QyanU0Y2pMYXk3Q21DTUMySS9PWXlYWklyM2NaellvRlVTRVVZeVhodnBGZ2RVQkw0VkJza3Y3b2VhV2NmVmZIN1I5VmFCNng3K1ZpV1BLMnNrZE84dmk3NW1YNGVUNjJWWWVwblVDb2hBaHFBYkQrZ3VHckNLdTZCWHAwNEVZbGpacUpqR3Nn&secret=uftm',
                                  'data_type': 'csv',
                                  'sep': ';',
                                  'index_col': 'id',
                                  'encoding': 'ISO-8859-1'},
                       'discentes': {'resource': 'integrado/?to=RTZjcGZxTGFsSkFOOXRhSkpVdm5ELzBmWjZPUjNwZVNDdzA3NzFoRzcxenlYcG9nTDdyZ3YyT1QyanU0Y2pMYXk3Q21DTUMySS9PWXlYWklyM2NaellvRlVTRVVZeVhodnBGZ2RVQkw0VkJza3Y3b2VhV2NmVmZIN1I5VmFCNng3K1ZpV1BLMnNrZE84dmk3NW1YNGVZeWJjeS8vNTRjanVvYnAvK09nQjNaRVpGeU9wZjlydlRETzZOZXBzWXBW&secret=uftm',
                                     'data_type': 'csv',
                                     'sep': ';',
                                     'index_col': 'id'}}},
 'uff': {'consumer': 'FileConsumer',
         'main_url': 'https://dados.uff.br',
         'colecoes': {'docentes': {'resource': 'dataset/be9ff610-b4ec-4f8a-8fee-b6bb9fc55d7a/resource/4b96d1f1-c4f1-4de9-b0e8-bb6f2c98fbc7/download/rh-docentes-2022-2.csv',
                                   'data_type': 'csv',
                                   'query': "desc_cargo.str.contains('PROF')",
                                   'encoding': 'ISO-8859-1'},
                      'cursos': {'resource': 'dataset/e4cab554-8023-4562-8a5f-623439076b45/resource/1f73421a-d377-4b4d-bcd5-004a0a590ee5/download/grad-cursos-2022-2.csv',
                                 'data_type': 'csv',
                                 'encoding': 'ISO-8859-1'}}}}

# Comentários deixados no config original, por instituição e por instituição/coleção.
NOTAS_INST = {'unifesspa': 'Timeout',
 'ifms': 'Não Atualizavel',
 'ufsb': 'Erro: Portal fora do ar',
 'ufpe': 'Não atualizavel',
 'ifmt': 'Não atualizavel',
 'ifrr': 'Ajustar formacao com números.',
 'ifs': 'TODO Erro 403',
 'ifro': 'Não atualizavél',
 'ufs': 'Dando timeout',
 'unb': 'Não atualizável',
 'ufg': 'Não atualizável, apenas stricto_sensu',
 'ufpb': 'Não atualizável',
 'ufc': 'Não atualizável',
 'ufob': 'Não atualizável #403 Forbidden mas o arquivo baixa',
 'unifesp': 'Não atualizável',
 'ufu': 'Não atualizável',
 'ufabc': 'Não atualizável',
 'ufes': 'Não atualizável',
 'unirio': 'Não atualizável',
 'ufmt': "Não atualizável | [revisar] chave 'ufmt' usa URL/recurso da UFTM (sistemas.uftm.edu.br), não da "
         'UFMT',
 'uff': 'Não atualizável'}
NOTAS_COL = {'ifce/discentes': 'IFCE(discentes) está com o erro http.client.IncompleteRead',
 'ufba/cursos': 'Stricto Sensu'}

CAMPOS = [
    "data_coleta", "instituicao", "colecao", "consumer", "url_alvo", "anotacao_config",
    "status", "http_status", "ssl_invalido", "tempo_resposta_s", "tempo_download_s",
    "formato", "criado", "ultima_modificacao", "tamanho_bytes",
    "total_registros", "n_colunas", "pct_celulas_vazias",
    "campos_canonicos_total", "campos_canonicos_achados", "cobertura_canonica",
    "colunas", "erro",
]


def fetch(url, params=None, stream=False, timeout=30, tries=2):
    """GET com retry. Se o certificado for inválido, repete sem verificar e sinaliza."""
    ssl_invalido, err = False, "erro_conexao"
    for _ in range(tries):
        try:
            try:
                r = requests.get(url, params=params, timeout=timeout, stream=stream, headers=HEADERS)
            except requests.exceptions.SSLError:
                ssl_invalido = True
                r = requests.get(url, params=params, timeout=timeout, stream=stream,
                                 headers=HEADERS, verify=False)
            return r, ssl_invalido, None
        except requests.exceptions.Timeout:
            err = "timeout"
        except requests.exceptions.RequestException as e:
            err = f"erro_conexao: {type(e).__name__}"
            if not dominio_existe(url):  # portal desativado: falha definitiva, não instabilidade
                return None, ssl_invalido, "dominio_inexistente: o nome do servidor não existe no DNS"
        time.sleep(2)
    return None, ssl_invalido, err


def dominio_existe(url):
    try:
        socket.getaddrinfo(urlparse(url).hostname, 443)
        return True
    except (socket.gaierror, UnicodeError, TypeError):
        return False


def normaliza(cols):
    return [str(c).strip().lower().replace(" ", "_") for c in cols]


def metricas(df, colecao, mapeamento):
    """Completude (células vazias) e interoperabilidade (campos canônicos reconhecidos)."""
    df = df.copy()
    df.columns = normaliza(df.columns)
    # _id/_full_text são artefatos do CKAN, não colunas do dado original
    df = df.drop(columns=[c for c in ("_id", "_full_text") if c in df.columns])
    campos = mapeamento.get(colecao, {})
    achados = [c for c, aliases in campos.items() if any(a.lower() in df.columns for a in aliases)]
    out = {
        "n_colunas": len(df.columns),
        "colunas": ";".join(df.columns[:40]),
        "campos_canonicos_total": len(campos),
        "campos_canonicos_achados": len(achados),
        "cobertura_canonica": round(len(achados) / len(campos), 3) if campos else None,
        "pct_celulas_vazias": None,
    }
    if df.size:
        vazio = df.isna() | (df.astype(str).apply(lambda s: s.str.strip()) == "")
        out["pct_celulas_vazias"] = round(float(vazio.values.mean()) * 100, 2)
    return out


def auditar_ckan(base, params, colecao, mapeamento, amostra):
    base = base.rstrip("/")
    rid = params["resource_id"]
    row = {"url_alvo": f"{base}/api/action/datastore_search?resource_id={rid}"}

    r, ssl_inv, err = fetch(f"{base}/api/action/resource_show", params={"id": rid})
    row["ssl_invalido"] = ssl_inv
    if r is not None and r.status_code == 200:
        try:
            res = r.json()["result"]
            row.update(formato=res.get("format"), criado=res.get("created"),
                       ultima_modificacao=res.get("last_modified") or res.get("metadata_modified"))
        except (ValueError, KeyError):
            pass

    t0 = time.time()
    r, ssl_inv2, err = fetch(f"{base}/api/action/datastore_search",
                             params={"resource_id": rid, "limit": amostra})
    row["tempo_resposta_s"] = round(time.time() - t0, 2)
    row["ssl_invalido"] = ssl_inv or ssl_inv2
    if r is None:
        row.update(status=err.split(":")[0], erro=err)
        return row
    row["http_status"] = r.status_code
    if r.status_code != 200:
        row["status"] = f"http_{r.status_code}"
        return row
    try:
        result = r.json()["result"]
        row["total_registros"] = result.get("total")
        df = pd.DataFrame(result.get("records", []))
        row["status"] = "ok"
        row.update(metricas(df, colecao, mapeamento))
    except Exception as e:  # noqa: BLE001
        row.update(status="erro_parse", erro=f"{type(e).__name__}: {e}")
    return row


def ler_csv(buf, params, completo, amostra):
    """Lê CSV. Sem sep/encoding no config, detecta o separador e tenta UTF-8 e depois Latin-1."""
    encs = [params["encoding"]] if params.get("encoding") else ["utf-8", "latin-1"]
    ultimo = None
    for enc in encs:
        buf.seek(0)
        kw = dict(decimal=params.get("decimal", "."), encoding=enc, on_bad_lines="skip")
        if params.get("sep"):
            kw["sep"] = params["sep"]
        else:
            kw.update(sep=None, engine="python")
        if not completo:
            kw["nrows"] = amostra
        try:
            return pd.read_csv(buf, **kw)
        except UnicodeDecodeError as e:
            ultimo = e
    raise ultimo


def auditar_arquivo(base, params, colecao, mapeamento, amostra):
    rec = params["resource"]
    url = rec if rec.lower().startswith(("http://", "https://")) else f"{base.rstrip('/')}/{rec}"
    dtype = params.get("data_type", "json")
    row = {"url_alvo": url, "formato": dtype}

    t0 = time.time()
    r, ssl_inv, err = fetch(url, stream=True, timeout=60)
    row["tempo_resposta_s"] = round(time.time() - t0, 2)
    row["ssl_invalido"] = ssl_inv
    if r is None:
        row.update(status=err.split(":")[0], erro=err)
        return row
    row["http_status"] = r.status_code
    if r.status_code != 200:
        row["status"] = f"http_{r.status_code}"
        r.close()
        return row

    row["ultima_modificacao"] = r.headers.get("Last-Modified")
    row["tamanho_bytes"] = r.headers.get("Content-Length")
    buf, completo = io.BytesIO(), True
    inicio = time.time()
    try:
        for chunk in r.iter_content(1 << 16):
            buf.write(chunk)
            if buf.tell() >= MAX_BYTES:
                completo = False
                break
            if time.time() - inicio > MAX_SEGUNDOS_DOWNLOAD:
                completo = False
                row["erro"] = f"download interrompido após {MAX_SEGUNDOS_DOWNLOAD} s"
                break
    except requests.exceptions.RequestException as e:
        r.close()
        row.update(status="erro_conexao", erro=f"erro_conexao durante o download: {type(e).__name__}")
        return row
    r.close()
    row["tempo_download_s"] = round(time.time() - inicio, 1)
    buf.seek(0)

    try:
        if dtype == "csv":
            df = ler_csv(buf, params, completo, amostra)
        elif dtype == "json":
            if not completo:
                row.update(status="ok_parcial", erro="arquivo > limite; JSON não parseado")
                return row
            df = pd.read_json(buf)
        elif dtype in ("xls", "ods"):
            if not completo:
                row.update(status="ok_parcial", erro="arquivo > limite; planilha não parseada")
                return row
            df = pd.read_excel(buf, engine="odf" if dtype == "ods" else "openpyxl")
        else:
            row.update(status="erro_parse", erro=f"data_type desconhecido: {dtype}")
            return row
        row["total_registros"] = len(df) if completo else None
        row["status"] = "ok" if completo else "ok_parcial"
        row.update(metricas(df.head(amostra), colecao, mapeamento))
    except Exception as e:  # noqa: BLE001
        row.update(status="erro_parse", erro=f"{type(e).__name__}: {str(e)[:200]}")
    return row


def tarefa(inst, colecao, cfg_inst, params, mapeamento, amostra, nota):
    fn = auditar_ckan if "resource_id" in params else auditar_arquivo
    row = fn(cfg_inst["main_url"], params, colecao, mapeamento, amostra)
    row.update(data_coleta=datetime.now(timezone.utc).isoformat(timespec="seconds"),
               instituicao=inst, colecao=colecao, consumer=cfg_inst["consumer"],
               anotacao_config=nota)
    return row


def nota_de(inst, colecao):
    partes = [NOTAS_INST.get(inst, ""), NOTAS_COL.get(f"{inst}/{colecao}", "")]
    return " | ".join(p for p in partes if p)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--alvos", help="JSON com instituicoes (e opcionalmente mapeamento); substitui a lista embutida")
    ap.add_argument("--filtro", help="siglas separadas por vírgula (ex.: ufma,ufpe)")
    ap.add_argument("--colecoes", help="coleções separadas por vírgula (ex.: docentes,cursos)")
    ap.add_argument("--saida", default="auditoria.csv")
    ap.add_argument("--amostra", type=int, default=1000, help="linhas para métricas de completude")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--dry-run", action="store_true", help="só lista os alvos")
    args = ap.parse_args()

    mapeamento, insts = MAPEAMENTO, INSTITUICOES
    if args.alvos:
        ext = json.loads(Path(args.alvos).read_text(encoding="utf-8"))
        insts = ext["instituicoes"]
        mapeamento = ext.get("mapeamento", MAPEAMENTO)

    siglas = {s.strip() for s in args.filtro.split(",")} if args.filtro else None
    cols = {s.strip() for s in args.colecoes.split(",")} if args.colecoes else None
    alvos = [(i, c, v, p) for i, v in insts.items() if not siglas or i in siglas
             for c, p in v["colecoes"].items() if not cols or c in cols]
    print(f"{len({a[0] for a in alvos})} instituições, {len(alvos)} coleções")
    if args.dry_run:
        for i, c, v, _ in alvos:
            print(f"  {i:14s} {c:10s} {v['consumer']}")
        return

    rows = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(tarefa, i, c, v, p, mapeamento, args.amostra, nota_de(i, c))
                for i, c, v, p in alvos]
        for n, f in enumerate(as_completed(futs), 1):
            row = f.result()
            rows.append(row)
            print(f"[{n}/{len(alvos)}] {row['instituicao']}/{row['colecao']}: {row.get('status')}")

    rows.sort(key=lambda r: (r["instituicao"], r["colecao"]))
    with open(args.saida, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    print(f"\nGravado em {args.saida}")
    print(pd.Series([r.get("status") for r in rows]).value_counts().to_string())


if __name__ == "__main__":
    main()
