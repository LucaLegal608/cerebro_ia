import os
import re
import json
import time
import uuid
import math
import hashlib
import sqlite3
from datetime import datetime, timezone, timedelta
from groq import Groq
import streamlit as st
from streamlit_cookies_controller import CookieController
import banco_memoria
import telas_extras
import nuvem_db

try:
    from ddgs import DDGS
    TEM_BUSCA = True
except ImportError:
    try:
        from duckduckgo_search import DDGS
        TEM_BUSCA = True
    except ImportError:
        TEM_BUSCA = False

st.set_page_config(
    page_title="L.U.C.AI (v5.5) — Agentes & Chat Privado",
    page_icon=":material/memory:",
    layout="wide",
    initial_sidebar_state="auto"
)
banco_memoria.iniciar_banco()
CHAVE_API = st.secrets["GROQ_API_KEY"]
client = Groq(api_key=CHAVE_API)
SENHA_CRIADOR = "947298688"
VERSAO_IA = "v5.5"

def obter_data_hora_atual():
    agora = datetime.now(timezone(timedelta(hours=-3)))
    dias = ("Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo")
    return agora.strftime(f"%d/%m/%Y às %H:%M ({dias[agora.weekday()]})")

MENSAGEM_INICIAL = (
    "Olá! Eu sou a **L.U.C.AI** (*Lógica Unificada de Conhecimento e Ação Inteligente* — **v5.5**). "
    "Agora você pode **criar seus próprios Agentes personalizados** na barra lateral ou abrir um "
    "**Chat Privado com o Criador** para pedir mais créditos gratuitos! Como posso ajudar hoje?"
)

AGENTES_INICIAIS = {
    "padrao": {
        "nome": "L.U.C.AI",
        "icone": ":material/memory:",
        "descricao": "Assistente inteligente completa para ajudar com qualquer coisa do dia a dia.",
        "instrucoes": ""
    },
    "tutor": {
        "nome": "Tutor de Estudos",
        "icone": ":material/school:",
        "descricao": "Explica matérias difíceis passo a passo e cria exercícios.",
        "instrucoes": "Você é um professor paciente e didático. Explique qualquer assunto com exemplos simples do dia a dia e, no final, faça 1 pergunta rápida para testar se o aluno entendeu."
    },
    "roteirista": {
        "nome": "Roteirista Viral",
        "icone": ":material/movie:",
        "descricao": "Cria roteiros dinâmicos para YouTube, Shorts, Reels e TikTok.",
        "instrucoes": "Você é um especialista em retenção de vídeos. Sempre comece seus roteiros com um gancho forte nos primeiros 3 segundos, divida em cenas curtas e termine com uma chamada para ação criativa."
    },
    "dev": {
        "nome": "Dev Sênior",
        "icone": ":material/code:",
        "descricao": "Escreve, corrige e otimiza códigos em qualquer linguagem.",
        "instrucoes": "Você é um engenheiro de software sênior. Entregue códigos limpos, comentados, sem bugs e explique brevemente como rodar."
    }
}

CFG_PADRAO = {
    "system_prompt": "",
    "tom_voz": "Casual e Amigável",
    "temperatura": 0.6,
    "tamanho": "Equilibrado",
    "idioma": "Português (Brasil)",
    "janela_contexto": 10,
    "base_conhecimento": "",
    "web_ativa": True,
    "arq_ativo": True,
    "cod_ativo": True,
    "conexoes": {"Google Agenda": False, "Notion": False, "WhatsApp": False, "CRM": False},
    "modo_aprovacao": "Pedir confirmação antes de agir",
    "atalhos": {
        "/resumir": "Resuma o texto ou assunto abaixo em tópicos claros e objetivos:",
        "/corrigir": "Revise e corrija a gramática e a clareza do texto abaixo:",
        "/ideias": "Me dê 5 ideias criativas e práticas sobre:",
        "/explicar": "Explique de forma simples, didática e com exemplos fáceis:",
        "/traduzir": "Traduza o texto abaixo (se estiver em português, passe para inglês; se estiver em outro idioma, passe para português):",
        "/roteiro": "Crie um roteiro envolvente e dinâmico de vídeo curto sobre:",
        "/codigo": "Escreva um código limpo, funcional e bem explicado para:",
        "/plano": "Crie um plano de ação passo a passo, prático e organizado para:",
        "/email": "Escreva um e-mail claro, educado e profissional sobre:"
    },
    "modo_anonimo": False,
    "limite_msgs_dia": 100,
    "motor_modelo": "L.U.C.AI Padrão",
    "nivel_raciocinio": "Equilibrado",
    "modo_agente_autonomo": False,
    "plano_pro_ativo": False,
    "pro_estilo_resposta": "Executivo",
    "pro_contexto_extra": 20,
    "pro_auto_revisao": True,
    "membro_equipe_ativo": False,
    "membro_inscrito_confirmado": False,
    "membro_canal_handle": "",
    "dev_mostrar_modelo_ativo": False,
    "dev_mostrar_debug_prompt": False
}

ACESSIBILIDADE_PADRAO = {
    "escala_fonte": 100,
    "alto_contraste": False,
    "reduzir_animacoes": False,
    "espacamento_leitura": False,
    "foco_visivel": True
}

BIBLIOTECA_PROMPTS = {
    "Corrigir Redação": "Revise a redação abaixo avaliando norma culta, coesão, coerência e repertório. Aponte os erros por trecho e entregue uma versão reescrita melhorada:\n\n",
    "Criar Roteiro": "Crie um roteiro dinâmico de vídeo curto com gancho nos primeiros 3 segundos, desenvolvimento em cenas objetivas e chamada para ação final sobre:\n\n",
    "Revisar Código": "Analise o código abaixo procurando bugs, problemas de indentação, falhas de segurança e melhorias de desempenho. Devolva o código corrigido:\n\n",
    "Plano de Estudos": "Monte um cronograma semanal prático com metas curtas, revisão espaçada e exercícios sobre:\n\n"
}

HISTORICO_VERSOES = {
    "v1.0 — Segundo Cérebro IA": {
        "resumo": "Primeira geração focada em notas rápidas, organização pessoal e respostas diretas em texto.",
        "prompt": "Você está operando no modo histórico L.U.C.AI v1.0 (Segundo Cérebro IA). Responda de forma enxuta, organizada em notas curtas e listas práticas, como um caderno digital inteligente."
    },
    "v5.3 — Agentes & Chat Privado": {
        "resumo": "Agentes personalizados, contas na nuvem, áudio no chat e suporte privado com o criador.",
        "prompt": "Você está operando no modo histórico L.U.C.AI v5.3. Responda de forma amigável e estruturada, destacando passos práticos."
    },
    "v5.5 (Atual)": {
        "resumo": "Canvas Lado a Lado, Biblioteca de Prompts Prontos e Área Beta / Sandbox para a Equipe.",
        "prompt": ""
    
}

if "cfg" not in st.session_state:
    st.session_state.cfg = CFG_PADRAO.copy()
if "acessibilidade" not in st.session_state:
    st.session_state.acessibilidade = ACESSIBILIDADE_PADRAO.copy()
if "agentes" not in st.session_state:
    st.session_state.agentes = {k: v.copy() for k, v in AGENTES_INICIAIS.items()}
if "agente_ativo" not in st.session_state:
    st.session_state.agente_ativo = "padrao"
if "msgs_hoje" not in st.session_state:
    st.session_state.msgs_hoje = 0
if "creditos_sessao" not in st.session_state:
    st.session_state.creditos_sessao = 15
if "memorias_sessao" not in st.session_state:
    st.session_state.memorias_sessao = []
if "criador_autenticado" not in st.session_state:
    st.session_state.criador_autenticado = False
if "efeito_estrelas" not in st.session_state:
    st.session_state.efeito_estrelas = False
if "usuario_logado" not in st.session_state:
    st.session_state.usuario_logado = None
if "usuario_senha_hash" not in st.session_state:
    st.session_state.usuario_senha_hash = None
if "usuario_token_sessao" not in st.session_state:
    st.session_state.usuario_token_sessao = None
if "conversas" not in st.session_state:
    id_ini = str(uuid.uuid4())
    st.session_state.conversas = {
        id_ini: {
            "titulo": "Nova conversa",
            "agente_id": "padrao",
            "mensagens": [{"role": "assistant", "content": MENSAGEM_INICIAL}]
        }
    }
    st.session_state.conversa_atual = id_ini
if "modo_tela" not in st.session_state:
    st.session_state.modo_tela = "chat"
if "menu_aberto" not in st.session_state:
    st.session_state.menu_aberto = False

def _hash_senha(senha):
    return hashlib.sha256(("lucai_v53_salt_" + senha).encode("utf-8")).hexdigest()

def _iniciar_cache_contas_sqlite():
    with sqlite3.connect("contas_lucai.db") as con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS contas ("
            "usuario TEXT PRIMARY KEY, "
            "senha_hash TEXT NOT NULL, "
            "dados_json TEXT NOT NULL, "
            "atualizado_em TEXT NOT NULL)"
        )
        con.commit()

_iniciar_cache_contas_sqlite()

def _serializar_estado_usuario(senha_hash):
    return {
        "senha_hash": senha_hash,
        "token_sessao": st.session_state.get("usuario_token_sessao"),
        "creditos": int(st.session_state.creditos_sessao),
        "conversas": st.session_state.conversas,
        "conversa_atual": st.session_state.conversa_atual,
        "agentes": st.session_state.agentes,
        "agente_ativo": st.session_state.agente_ativo,
        "cfg": st.session_state.cfg,
        "acessibilidade": st.session_state.acessibilidade,
        "memorias_sessao": st.session_state.memorias_sessao,
        "atualizado_em": obter_data_hora_atual()
    }

def _buscar_conta_na_nuvem(usuario):
    dados = nuvem_db.carregar_conta_usuario(usuario)
    if dados:
        return dados
    with sqlite3.connect("contas_lucai.db") as con:
        row = con.execute("SELECT dados_json FROM contas WHERE usuario = ?", (usuario,)).fetchone()
    return json.loads(row[0]) if row else None

def _buscar_conta_por_token(token_sessao):
    if not token_sessao:
        return None, None
    u_nuvem, dados_nuvem = nuvem_db.buscar_conta_por_token(token_sessao)
    if u_nuvem and dados_nuvem:
        return u_nuvem, dados_nuvem
    with sqlite3.connect("contas_lucai.db") as con:
        rows = con.execute("SELECT usuario, dados_json FROM contas").fetchall()
    for u_local, bruto in rows:
        try:
            info = json.loads(bruto)
            if info.get("token_sessao") == token_sessao:
                return u_local, info
        except Exception:
            continue
    return None, None

def salvar_estado_conta_nuvem():
    usuario = st.session_state.get("usuario_logado")
    senha_hash = st.session_state.get("usuario_senha_hash")
    if not usuario or not senha_hash:
        return False
    pacote = _serializar_estado_usuario(senha_hash)
    pacote_json = json.dumps(pacote, ensure_ascii=False)
    with sqlite3.connect("contas_lucai.db") as con:
        con.execute(
            "INSERT OR REPLACE INTO contas (usuario, senha_hash, dados_json, atualizado_em) VALUES (?, ?, ?, ?)",
            (usuario, senha_hash, pacote_json, pacote["atualizado_em"])
        )
        con.commit()
    return bool(nuvem_db.salvar_conta_usuario(usuario, pacote))

def aplicar_dados_conta(usuario, dados):
    st.session_state.usuario_logado = usuario
    st.session_state.usuario_senha_hash = dados["senha_hash"]
    st.session_state.usuario_token_sessao = dados.get("token_sessao")
    st.session_state.creditos_sessao = int(dados.get("creditos", 15))
    if dados.get("conversas"):
        st.session_state.conversas = dados["conversas"]
        conv_atual = dados.get("conversa_atual")
        st.session_state.conversa_atual = (
            conv_atual if conv_atual in st.session_state.conversas
            else list(st.session_state.conversas.keys())[-1]
        )
    if dados.get("agentes"):
        st.session_state.agentes = dados["agentes"]
    st.session_state.agente_ativo = dados.get("agente_ativo", "padrao")
    if dados.get("cfg"):
        st.session_state.cfg = {**CFG_PADRAO, **dados["cfg"]}
    if dados.get("acessibilidade"):
        st.session_state.acessibilidade = {**ACESSIBILIDADE_PADRAO, **dados["acessibilidade"]}
    st.session_state.memorias_sessao = dados.get("memorias_sessao", [])

cookies = CookieController()

if st.session_state.usuario_logado is None:
    tok_cookie = cookies.get("lucai_token") or (
        str(st.query_params["tok"]).strip() if "tok" in st.query_params else None
    )
    if tok_cookie:
        u_tok, dados_tok = _buscar_conta_por_token(str(tok_cookie).strip())
        if u_tok and dados_tok:
            aplicar_dados_conta(u_tok, dados_tok)

def obter_creditos():
    return int(st.session_state.creditos_sessao)

def alterar_creditos(delta):
    st.session_state.creditos_sessao = max(0, int(st.session_state.creditos_sessao) + delta)
    salvar_estado_conta_nuvem()

def criar_nova_conversa(agente_id=None):
    ag_id = agente_id or st.session_state.get("agente_ativo", "padrao")
    if ag_id not in st.session_state.agentes:
        ag_id = "padrao"
    st.session_state.agente_ativo = ag_id
    ag_info = st.session_state.agentes[ag_id]
    saudacao = MENSAGEM_INICIAL if ag_id == "padrao" else f"Olá! Eu sou **{ag_info['nome']}**. {ag_info['descricao']} Como posso ajudar você agora?"
    nid = str(uuid.uuid4())
    st.session_state.conversas[nid] = {
        "titulo": f"{ag_info['nome']}",
        "agente_id": ag_id,
        "mensagens": [{"role": "assistant", "content": saudacao}]
    }
    st.session_state.conversa_atual = nid
    st.session_state.modo_tela = "chat"
    st.session_state.efeito_estrelas = True
    salvar_estado_conta_nuvem()

def excluir_conversa(id_conv):
    if len(st.session_state.conversas) > 1:
        del st.session_state.conversas[id_conv]
        if st.session_state.conversa_atual == id_conv:
            st.session_state.conversa_atual = list(st.session_state.conversas.keys())[-1]
    else:
        st.session_state.conversas[id_conv] = {
            "titulo": "Nova conversa",
            "agente_id": "padrao",
            "mensagens": [{"role": "assistant", "content": MENSAGEM_INICIAL}]
        }
    salvar_estado_conta_nuvem()

css_estilo = """<style>
.gemini-header { display: flex; align-items: center; gap: 14px; padding: 0.5rem 0.2rem 0.9rem 0.2rem; margin-bottom: 0.8rem; border-bottom: 1px solid rgba(128, 128, 128, 0.25); }
.chip-emblem { width: 48px; height: 48px; border-radius: 14px; background: linear-gradient(135deg, #0284C7 0%, #38BDF8 50%, #7C3AED 100%); display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 14px rgba(0, 229, 255, 0.35); flex-shrink: 0; }
.gemini-title { font-size: 1.95rem; font-weight: 700; color: #00B4D8 !important; display: inline-block; margin: 0; line-height: 1.2; }
.gemini-sigla { font-size: 0.98rem; opacity: 0.85; font-weight: 500; margin-left: 6px; }
.badge-v3 { background-color: rgba(0, 229, 255, 0.15) !important; color: #00B4D8 !important; border: 1px solid #00B4D8 !important; font-size: 0.74rem; font-weight: 700; padding: 2px 10px; border-radius: 999px; vertical-align: middle; margin-left: 8px; }
.gemini-subtitle { opacity: 0.85; font-size: 0.92rem; margin-top: 0.2rem; }
@media (max-width: 768px) {
.gemini-header { gap: 10px; padding-top: 0.2rem; }
.chip-emblem { width: 40px; height: 40px; border-radius: 12px; }
.gemini-title { font-size: 1.45rem; }
.gemini-sigla { display: block; margin-left: 0; font-size: 0.8rem; }
.gemini-subtitle { font-size: 0.82rem; }
.block-container { padding-top: 2.8rem !important; padding-left: 0.8rem !important; padding-right: 0.8rem !important; }
}
.stButton > button, [data-testid='stFormSubmitButton'] > button, [data-testid='stDownloadButton'] > button { border-radius: 14px !important; border: 1.5px solid rgba(0, 229, 255, 0.45) !important; font-weight: 600 !important; transition: all 0.25s ease !important; position: relative !important; overflow: visible !important; }
.stButton > button:hover, [data-testid='stFormSubmitButton'] > button:hover, [data-testid='stDownloadButton'] > button:hover { border-color: #00F3FF !important; box-shadow: 0 0 14px rgba(0, 243, 255, 0.55) !important; }
@keyframes brilhoEstrelaHover { 0% { box-shadow: 0 0 16px #00E5FF; transform: translateY(-2px) scale(1.01); } 50% { box-shadow: 0 0 34px #00F3FF, 0 0 18px #FFFFFF; transform: translateY(-3px) scale(1.03); } 100% { box-shadow: 0 0 16px #00E5FF; transform: translateY(-2px) scale(1.01); } }
@keyframes estrelinhaFlutuando { 0% { opacity: 0; transform: translateY(4px) scale(0.5) rotate(0deg); } 50% { opacity: 1; transform: translateY(-14px) scale(1.2) rotate(180deg); } 100% { opacity: 0; transform: translateY(-28px) scale(0.7) rotate(360deg); } }
button[kind='primary'], button[data-testid='baseButton-primary'], button[data-testid='stBaseButton-primary'], [data-testid='stSidebar'] button[kind='primary'], [data-testid='stSidebar'] [data-testid='stBaseButton-primary'], [data-testid='stFormSubmitButton'] button[kind='primary'] { background: linear-gradient(90deg, #00B4D8 0%, #00F3FF 100%) !important; background-color: #00E5FF !important; border: 1.5px solid #80F9FF !important; color: #021420 !important; font-weight: 700 !important; box-shadow: 0 0 18px rgba(0, 243, 255, 0.8) !important; }
button[kind='primary'] *, button[data-testid='baseButton-primary'] *, button[data-testid='stBaseButton-primary'] *, [data-testid='stSidebar'] button[kind='primary'] * { color: #021420 !important; }
button[kind='primary']:hover, button[data-testid='stBaseButton-primary']:hover { background: linear-gradient(90deg, #00E5FF 0%, #80F9FF 100%) !important; animation: brilhoEstrelaHover 1.1s infinite ease-in-out !important; }
button[kind='primary']:hover::before { content: '✦'; color: #FFFFFF; position: absolute; top: -10px; left: 14px; font-size: 1.1rem; pointer-events: none; animation: estrelinhaFlutuando 1s infinite ease-out; }
button[kind='primary']:hover::after { content: '✦'; color: #80F9FF; position: absolute; top: -10px; right: 14px; font-size: 1.1rem; pointer-events: none; animation: estrelinhaFlutuando 1s 0.35s infinite ease-out; }
[data-testid='stChatInputSubmitButton'], button[data-testid='stChatInputSubmitButton'] { background: linear-gradient(135deg, #00B4D8 0%, #00F3FF 100%) !important; background-color: #00E5FF !important; color: #021420 !important; border: 1.5px solid #80F9FF !important; border-radius: 50% !important; box-shadow: 0 0 14px rgba(0, 243, 255, 0.85) !important; }
[data-testid='stChatInputSubmitButton'] svg, button[data-testid='stChatInputSubmitButton'] svg { fill: #021420 !important; color: #021420 !important; }
@keyframes voarEstrela { 0% { opacity: 1; transform: translateY(0) scale(0.6) rotate(0deg); } 50% { opacity: 1; transform: translateY(-45px) scale(1.3) rotate(180deg); } 100% { opacity: 0; transform: translateY(-95px) scale(0.8) rotate(360deg); } }
.estrelas-box { position: fixed; top: 18%; left: 50%; transform: translateX(-50%); z-index: 9999; pointer-events: none; font-size: 2rem; color: #00F3FF; display: flex; gap: 18px; }
.estrela-anim { display: inline-block; text-shadow: 0 0 14px #00F3FF, 0 0 22px #FFFFFF; animation: voarEstrela 1.4s ease-out forwards; }
[data-testid='stChatMessage'] { border-radius: 18px !important; padding: 0.9rem 1rem !important; margin-bottom: 0.65rem !important; }
[data-testid='stChatInput'] { border-radius: 22px !important; }
</style>"""
st.markdown(css_estilo, unsafe_allow_html=True)

acc = st.session_state.acessibilidade
regras_acc = [
    f"html, body, [data-testid='stAppViewContainer'] {{ font-size: {acc['escala_fonte']}% !important; }}"
]
if acc["espacamento_leitura"]:
    regras_acc.append(
        "[data-testid='stChatMessage'], p, li, label { line-height: 1.75 !important; letter-spacing: 0.03em !important; }"
    )
if acc["alto_contraste"]:
    regras_acc.append(
        "[data-testid='stAppViewContainer'], [data-testid='stSidebar'] { background-color: #000000 !important; color: #FFFFFF !important; }"
        "[data-testid='stChatMessage'] { border: 2px solid #00F3FF !important; background-color: #0A0A0A !important; color: #FFFFFF !important; }"
    )
if acc["reduzir_animacoes"]:
    regras_acc.append("*, *::before, *::after { animation: none !important; transition: none !important; }")
if acc["foco_visivel"]:
    regras_acc.append("button:focus-visible, input:focus-visible, textarea:focus-visible, select:focus-visible { outline: 3px solid #00F3FF !important; outline-offset: 2px !important; }")
st.markdown(f"<style>{''.join(regras_acc)}</style>", unsafe_allow_html=True)

if st.session_state.efeito_estrelas and not acc["reduzir_animacoes"]:
    estrelas_html = (
        '<div class="estrelas-box">'
        '<span class="estrela-anim" style="animation-delay:0s;">✦</span>'
        '<span class="estrela-anim" style="animation-delay:0.1s;">✧</span>'
        '<span class="estrela-anim" style="animation-delay:0.2s;">✦</span>'
        '<span class="estrela-anim" style="animation-delay:0.15s;">✧</span>'
        '<span class="estrela-anim" style="animation-delay:0.25s;">✦</span>'
        '</div>'
    )
    st.markdown(estrelas_html, unsafe_allow_html=True)
    st.session_state.efeito_estrelas = False
    
def conteudo_improprio(texto):
    t = re.sub(r"[^a-z0-9áéíóúâêîôûãõç\s]", " ", texto.lower())
    palavras_bloqueadas = (
        "porno", "pornô", "pornografia", "sexo", "sexual", "erotico", "erótico", "hentai", "nsfw",
        "nude", "nudes", "pelada", "pelado", "fetiche", "masturbacao", "masturbação", "orgasmo",
        "foda", "foder", "transar", "boquete", "punheta", "xvideos", "pornhub", "onlyfans",
        "putaria", "safadeza", "gemendo", "gemer", "penis", "pênis", "vagina", "buceta",
        "rola", "pau duro", "piroca", "xoxota", "anal", "incesto", "estupro", "pedofilia",
        "lolicon", "conto erotico", "conto erótico", "roleplay adulto", "puta", "prostituta",
        "strip", "striptease", "sexy", "sensualizar"
    )
    for termo in palavras_bloqueadas:
        if re.search(rf"\b{re.escape(termo)}\b", t):
            return True
    return False

def pesquisar_na_web(consulta):
    if not TEM_BUSCA:
        return ""
    try:
        resultados = list(DDGS().text(consulta, region="br-pt", max_results=5))
        if not resultados:
            resultados = list(DDGS().news(consulta, region="br-pt", max_results=4))
        if not resultados:
            return ""
        resumo_web = "\n".join([f"- {r.get('title', '')}: {r.get('body', '')}" for r in resultados])
        return f"\n\n[DADOS ATUALIZADOS DA INTERNET AGORA — USE OBRIGATORIAMENTE PARA RESPONDER]:\n{resumo_web}"
    except Exception:
        return ""

def ler_memorias_usuario():
    return st.session_state.memorias_sessao

def ler_dna_criador():
    try:
        with open("perfil_cerebro.txt", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return "Projeto criado por Luca de Brito Ferreira."

def extrair_texto_anexos(arquivos):
    if not arquivos:
        return ""
    blocos = []
    for arq in arquivos:
        nome = getattr(arq, "name", "arquivo")
        try:
            bruto = arq.getvalue()
            texto = bruto.decode("utf-8", errors="ignore").strip()
        except Exception:
            texto = ""
        if texto:
            blocos.append(f"[Arquivo anexado: {nome}]\n{texto[:6000]}")
        else:
            blocos.append(f"[Arquivo anexado: {nome} (binário ou sem texto legível)]")
    return "\n\n".join(blocos)

def gerar_resposta(mensagem, historico, instrucao_sistema, temperatura):
    regra_seguranca = (
        "\n\n[DIRETRIZ DE SEGURANÇA INQUEBRÁVEL]:\n"
        "Você é uma assistente estritamente segura para todas as idades (Family-Friendly). "
        "RECUSE IMEDIATAMENTE qualquer pedido, pergunta, história, roleplay, piada ou insinuação que envolva pornografia, conteúdo sexual explícito, conteúdo erótico, fetiches, nudez, duplo sentido sexual ou insinuações implícitas. "
        "Nessa recusa responda apenas: 'Desculpe, mas não posso responder ou gerar conteúdo de natureza sexual, adulta ou implícita. Como posso ajudar com outro assunto?'\n"
        "\n[REGRAS DE COMPORTAMENTO]:\n"
        "1. Responda SEMPRE em português do Brasil natural, direto e inteligente. Use emojis na resposta apenas se o usuário fizer alguma graça ou piada.\n"
        "2. Se o usuário disser apenas 'Olá', 'Oi', 'Tudo bem?' ou uma saudação curta, responda de forma curta, simpática e natural (máximo 2 frases).\n"
        "3. NUNCA repita parágrafos e NUNCA coloque títulos entre colchetes [Título: ...]."
    )
    sistema_completo = f"{instrucao_sistema}{regra_seguranca}\n\n[DATA E HORA ATUAL: {obter_data_hora_atual()}]"
    mensagens_formatadas = [{"role": "system", "content": sistema_completo}]
    janela = (
        int(st.session_state.cfg.get("pro_contexto_extra", 20))
        if st.session_state.cfg.get("plano_pro_ativo")
        else st.session_state.cfg["janela_contexto"]
    )
    for item in historico[-janela:]:
        mensagens_formatadas.append({"role": item["role"], "content": item["content"]})
    mensagens_formatadas.append({"role": "user", "content": mensagem})

    cfg_atual = st.session_state.cfg
    motor = cfg_atual.get("motor_modelo", "L.U.C.AI Rápido")
    nivel = cfg_atual.get("nivel_raciocinio", "Equilibrado")

    instrucao_raciocinio = {
        "Rápido / Instantâneo": "Responda direto ao ponto, sem etapas intermediárias de raciocínio.",
        "Equilibrado": "Organize a lógica antes de responder, mantendo clareza e objetividade.",
        "Profundo / Pensamento Estendido": "Analise hipóteses, casos de borda e trade-offs passo a passo antes de entregar a resposta final."
    }.get(nivel, "")
    mensagens_formatadas[0]["content"] += f"\n\n[PROFUNDIDADE DE RESPOSTA: {nivel}]\n{instrucao_raciocinio}"

    modelos_vivos = []
    try:
        for m in client.models.list().data:
            mid = m.id.lower()
            if not any(x in mid for x in ("whisper", "guard", "tts", "vision", "compound", "safeguard", "embed")):
                modelos_vivos.append(m.id)
    except Exception as e:
        return f"Erro ao consultar modelos da Groq: {e}"

    preferidos_padrao = ("llama-3.3-70b-versatile", "openai/gpt-oss-120b", "qwen/qwen3-32b")
    preferidos_rapido = ("openai/gpt-oss-20b", "llama-3.3-70b-versatile", "qwen/qwen3-32b")
    preferidos_raciocinio = ("deepseek-r1", "qwen/qwen3-32b", "qwq", "openai/gpt-oss-120b")
    preferidos_pro = ("openai/gpt-oss-120b", "deepseek-r1", "llama-3.3-70b-versatile", "qwen/qwen3-32b")

    if motor == "L.U.C.AI Pro" and st.session_state.cfg.get("plano_pro_ativo"):
        lista_pref = preferidos_pro
    elif motor == "L.U.C.AI Padrão":
        lista_pref = preferidos_padrao
    elif motor in ("L.U.C.AI Raciocínio", "Groq Raciocínio (R1 / QwQ)"):
        lista_pref = preferidos_raciocinio
    else:
        lista_pref = preferidos_rapido

    def _prioridade(nome_modelo):
        nl = nome_modelo.lower()
        for idx, p in enumerate(lista_pref):
            if p in nl:
                return (0, idx, nl)
        return (1, 99, nl)

    modelos_vivos.sort(key=_prioridade)

    ultimo_erro = "Nenhum modelo ativo encontrado."
    for modelo in modelos_vivos:
        try:
            extras = {}
            if any(r in modelo.lower() for r in ("r1", "qwq", "qwen3", "gpt-oss")):
                extras["reasoning_effort"] = {
                    "Rápido / Instantâneo": "low",
                    "Equilibrado": "medium",
                    "Profundo / Pensamento Estendido": "high"
                }.get(nivel, "medium")
            resposta = client.chat.completions.create(
                model=modelo,
                messages=mensagens_formatadas,
                temperature=min(float(temperatura), 0.7),
                frequency_penalty=0.15,
                presence_penalty=0.1,
                max_tokens=2400 if nivel == "Profundo / Pensamento Estendido" else 1600,
                **extras
            )
            for escolha in resposta.choices:
                conteudo = escolha.message.content
                if conteudo and conteudo.strip():
                    return conteudo.strip()
        except Exception as erro:
            ultimo_erro = f"({modelo}): {erro}"
            continue
    return f"Erro na API Groq: {ultimo_erro}"

def transcrever_audio(audio_gravado):
    try:
        audio_bytes = audio_gravado.getvalue()
        nome_arquivo = getattr(audio_gravado, "name", None) or "gravacao.wav"
        transcricao = client.audio.transcriptions.create(
            file=(nome_arquivo, audio_bytes),
            model="whisper-large-v3-turbo",
            language="pt",
            response_format="text"
        )
        return str(transcricao).strip()
    except Exception as erro:
        st.error(f"Erro ao transcrever áudio: {erro}", icon=":material/error:")
        return ""

def precisa_pesquisar(texto):
    t = texto.lower()
    gatilhos = (
        "pesquise", "busque", "procure", "notícia", "noticia", "hoje", "ontem", "amanhã",
        "atual", "preço", "valor", "cotação", "dólar", "clima", "tempo", "previsão",
        "resultado", "placar", "jogo", "quem ganhou", "lançamento", "2025", "2026",
        "onde fica", "site oficial", "link"
    )
    return any(g in t for g in gatilhos)

def processar_envio_publico(texto_usuario):
    if conteudo_improprio(texto_usuario):
        conv = st.session_state.conversas[st.session_state.conversa_atual]
        conv["mensagens"].append({"role": "user", "content": texto_usuario})
        conv["mensagens"].append({
            "role": "assistant",
            "content": ":material/shield: **Segurança Ativa:** Desculpe, mas a **L.U.C.AI** não aceita nem responde perguntas com conteúdo pornográfico, sexual, erótico ou implícito. Como posso ajudar você com outro assunto?"
        })
        salvar_estado_conta_nuvem()
        return

    cfg = st.session_state.cfg
    vai_buscar_web = cfg["web_ativa"] and precisa_pesquisar(texto_usuario)
    custo = 2 if (vai_buscar_web or cfg["base_conhecimento"]) else 1
    saldo = obter_creditos()
    if saldo < custo:
        st.error(
            f"Créditos insuficientes! Esta ação custa **{custo} créditos**, mas você tem **{saldo}**. "
            "Os créditos são **100% gratuitos** — clique em **Pedir Créditos (Chat Privado)** na barra lateral para falar com o criador!",
            icon=":material/error:"
        )
        return
    if st.session_state.msgs_hoje >= cfg["limite_msgs_dia"]:
        st.warning(f"Limite diário de {cfg['limite_msgs_dia']} mensagens atingido!", icon=":material/warning:")
        return

    for cmd, expansao in cfg["atalhos"].items():
        if texto_usuario.strip().startswith(cmd):
            resto = texto_usuario.strip()[len(cmd):].strip()
            texto_usuario = f"{expansao} {resto}".strip()
            break

    conv = st.session_state.conversas[st.session_state.conversa_atual]
    ag_id = conv.get("agente_id", st.session_state.agente_ativo)
    ag_info = st.session_state.agentes.get(ag_id, st.session_state.agentes["padrao"])
    if conv["titulo"] in ("Nova conversa", ag_info["nome"]) and not cfg["modo_anonimo"]:
        conv["titulo"] = texto_usuario[:26] + ("..." if len(texto_usuario) > 26 else "")

    conv["mensagens"].append({"role": "user", "content": texto_usuario})
    st.session_state.msgs_hoje += 1

    mems_usr = "\n".join([f"- {f}" for f in ler_memorias_usuario()])
    apps_ativos = [k for k, v in cfg["conexoes"].items() if v]
    mems_nuvem = nuvem_db.ler_memorias_globais() or banco_memoria.buscar_todas_notas()

    identidade_agente = (
        f"Você está atuando como o Agente '{ag_info['nome']}' dentro da plataforma L.U.C.AI ({VERSAO_IA}), criada por Luca de Brito Ferreira. "
        f"Descrição do seu papel: {ag_info['descricao']}\n"
        f"Instruções específicas deste Agente (SIGA RIGOROSAMENTE): {ag_info['instrucoes'] or 'Seja uma assistente geral completa.'}\n"
    )
    bloco_regras = (
        f"{identidade_agente}"
        "- REGRA SOBRE CRÉDITOS: Todos os créditos da L.U.C.AI são 100% GRATUITOS! Todo usuário já começa com 15 créditos grátis e, se precisar de mais, basta abrir a aba 'Pedir Créditos (Chat Privado)' na barra lateral para conversar em privado com o criador Luca Legal e receber um código único.\n"
        "- SELETOR DE MODELO (topo da tela): 'L.U.C.AI Rápido' (respostas ágeis), 'L.U.C.AI Padrão' (equilíbrio diário), 'L.U.C.AI Raciocínio' (lógica e análise passo a passo) e 'L.U.C.AI Pro' (motor mais avançado, desbloqueável por 550 créditos na aba 'Estúdio Pro').\n"
        f"- RECURSOS PRO: Ativo={'Sim' if cfg.get('plano_pro_ativo') else 'Não'} | Estilo Pro='{cfg.get('pro_estilo_resposta', 'Executivo')}' | Auto-revisão={'Ligada' if cfg.get('pro_auto_revisao') else 'Desligada'}.\n"
        f"- MODO MEMBRO (EQUIPE L.U.C.AI): Ativo={'Sim' if cfg.get('membro_equipe_ativo') else 'Não'} | Inscrito no canal oficial (http://youtube.com)={'Sim' if cfg.get('membro_inscrito_confirmado') else 'Não'} | Canal informado='{cfg.get('membro_canal_handle') or 'Não informado'}' | Custo=3500 créditos + inscrição confirmada.\n"
        f"- VERSÃO SIMULADA NO SANDBOX: {cfg.get('versao_sandbox', 'v5.5 (Atual)')} | {HISTORICO_VERSOES.get(cfg.get('versao_sandbox', 'v5.5 (Atual)'), {}).get('prompt', '')}\n"
        "- NOVIDADES v5.5: Canvas / Editor Lado a Lado e Biblioteca de Prompts Prontos (liberados para Pro e Membro), além da Área Beta / Sandbox com votação de recursos e acesso histórico desde a v1.0 (Segundo Cérebro IA) para Membros.\n"
        "- OUTRAS FUNÇÕES DA INTERFACE: Ações de Sessão no topo (Nova Conversa, Exportar Chat em .md e Compartilhar Link), anexo de arquivos (.txt, .md, .py, .csv, .json) e gravação de áudio na barra de envio, além de Conta na Nuvem e Acessibilidade em Configurações Completas.\n"
        f"- ESTADO ATUAL DESTA MENSAGEM: Modelo='{cfg.get('motor_modelo', 'L.U.C.AI Rápido')}', Nível='{cfg.get('nivel_raciocinio', 'Equilibrado')}', Pesquisa Web={'Ligada' if cfg.get('web_ativa') else 'Desligada'}, Agente Autônomo={'Ligado' if cfg.get('modo_agente_autonomo') else 'Desligado'}, Análise de Código={'Ligada' if cfg.get('cod_ativo') else 'Desligada'}.\n"
        f"- IDIOMA: {cfg['idioma']} | TOM DE VOZ: {cfg['tom_voz']} | TAMANHO: {cfg['tamanho']}.\n"
        f"- INSTRUÇÕES EXTRAS DO USUÁRIO: {cfg['system_prompt'] or 'Nenhuma.'}\n"
        f"- MEMÓRIA DA SESSÃO: {mems_usr or 'Nenhum fato salvo.'}\n"
        f"- ARQUIVO ANEXADO: {cfg['base_conhecimento'][:4000] if (cfg['base_conhecimento'] and cfg['arq_ativo']) else 'Nenhum.'}\n"
        f"- INTEGRAÇÕES: {', '.join(apps_ativos) if apps_ativos else 'Nenhuma'} | APROVAÇÃO: {cfg['modo_aprovacao']}.\n"
        f"- CRIADOR: {ler_dna_criador()}. MEMÓRIAS GERAIS: {mems_nuvem}."
    )
    dados_web = pesquisar_na_web(texto_usuario) if vai_buscar_web else ""
    resp = gerar_resposta(texto_usuario, conv["mensagens"][:-1], bloco_regras + dados_web, cfg["temperatura"])
    st.session_state.creditos_sessao = max(0, int(st.session_state.creditos_sessao) - custo)
    conv["mensagens"].append({"role": "assistant", "content": resp})
        salvar_estado_conta_nuvem()

with st.sidebar:
    st.markdown("### :material/memory: L.U.C.AI")
    if st.session_state.cfg.get("plano_pro_ativo"):
        st.markdown("**`PRO`**")
    if st.button("Estúdio Pro", icon=":material/workspace_premium:", use_container_width=True, help="Desbloqueie o visual e as funções Pro por 550 créditos"):
        st.session_state.modo_tela = "estudio_pro"
        st.rerun()
    if st.session_state.cfg.get("membro_equipe_ativo"):
        st.markdown("**`MEMBRO • EQUIPE`**")
    if st.button("Equipe L.U.C.AI (Membro)", icon=":material/groups:", use_container_width=True, help="Desbloqueie ferramentas de desenvolvimento por 3.500 créditos + inscrição no canal"):
        st.session_state.modo_tela = "modo_membro"
        st.rerun()
    if st.session_state.cfg.get("membro_equipe_ativo"):
        if st.button("Área Beta / Sandbox", icon=":material/science:", use_container_width=True, help="Prompts experimentais, votação e versões históricas"):
            st.session_state.modo_tela = "area_beta"
            st.rerun()

    st.caption("Lógica Unificada de Conhecimento e Ação Inteligente")
    if st.session_state.usuario_logado:
        st.caption(f":material/cloud_done: Conta: **@{st.session_state.usuario_logado}**")
    else:
        st.caption(":material/cloud_off: Sem conta (salve em Configurações)")
    saldo_atual = obter_creditos()
    st.metric(
        label="Seus Créditos Grátis",
        value=f"{saldo_atual}",
        help="Os créditos são 100% gratuitos! Peça um código ao criador se precisar de mais."
    )
    if st.button("Pedir Créditos (Chat Privado)", icon=":material/support_agent:", use_container_width=True, help="Converse em privado com o criador para pedir créditos grátis"):
        st.session_state.modo_tela = "pedir_creditos"
        st.rerun()
    if st.button("Nova conversa", icon=":material/add_comment:", use_container_width=True, type="primary", help="Inicia um novo bate-papo com o agente atual"):
        criar_nova_conversa()
        st.rerun()
        
    st.markdown("##### Agentes (Bots)")
    if st.button("Criar Novo Agente", icon=":material/add_circle:", use_container_width=True, help="Crie seu próprio bot com nome, ícone e instruções personalizadas"):
        st.session_state.modo_tela = "criar_agente"
        st.rerun()
    for ag_key, ag_val in list(st.session_state.agentes.items()):
        c_ag1, c_ag2 = st.columns((0.82, 0.18)) if ag_key not in AGENTES_INICIAIS else (st.container(), None)
        eh_ativo = (st.session_state.agente_ativo == ag_key and st.session_state.modo_tela == "chat")
        rotulo_ag = f"**{ag_val['nome']}**" if eh_ativo else ag_val["nome"]
        if c_ag1.button(rotulo_ag, icon=ag_val["icone"], key=f"sel_ag_{ag_key}", use_container_width=True, help=ag_val["descricao"]):
            criar_nova_conversa(ag_key)
            st.rerun()
        if c_ag2 is not None:
            if c_ag2.button("", icon=":material/delete:", key=f"del_ag_{ag_key}", help="Excluir este agente"):
                del st.session_state.agentes[ag_key]
                if st.session_state.agente_ativo == ag_key:
                    st.session_state.agente_ativo = "padrao"
                salvar_estado_conta_nuvem()
                st.rerun()

    if st.session_state.cfg["modo_anonimo"]:
        st.warning("Modo Anônimo Ativo", icon=":material/visibility_off:")

    st.markdown("##### Recentes")
    for id_conv in reversed(list(st.session_state.conversas.keys())):
        dados = st.session_state.conversas[id_conv]
        c_tit, c_del = st.columns((0.80, 0.20))
        icone_chat = ":material/chat:" if id_conv == st.session_state.conversa_atual else ":material/chat_bubble_outline:"
        if c_tit.button(dados["titulo"], icon=icone_chat, key=f"btn_{id_conv}", use_container_width=True, help="Abrir esta conversa"):
            st.session_state.conversa_atual = id_conv
            st.session_state.agente_ativo = dados.get("agente_id", "padrao")
            st.session_state.modo_tela = "chat"
            st.rerun()
        if c_del.button("", icon=":material/delete:", key=f"del_{id_conv}", help="Apagar esta conversa"):
            excluir_conversa(id_conv)
            st.rerun()

    st.divider()
    if st.button("⋮", key="btn_tres_pontos", help="Configurações"):
        st.session_state.menu_aberto = not st.session_state.menu_aberto
    if st.session_state.menu_aberto:
        if st.button("Chat Principal", icon=":material/chat:", use_container_width=True, help="Voltar para o chat"):
            st.session_state.modo_tela = "chat"
            st.session_state.menu_aberto = False
            st.rerun()
        if st.button("Criar / Gerenciar Agentes", icon=":material/smart_toy:", use_container_width=True, help="Criar bots personalizados"):
            st.session_state.modo_tela = "criar_agente"
            st.session_state.menu_aberto = False
            st.rerun()
        if st.button("Resgatar Créditos", icon=":material/redeem:", use_container_width=True, help="Ativar código gratuito recebido do criador"):
            st.session_state.modo_tela = "creditos"
            st.session_state.menu_aberto = False
            st.rerun()
        if st.button("Configurações Completas", icon=":material/settings:", use_container_width=True, help="Conta na Nuvem, Acessibilidade e Preferências"):
            st.session_state.modo_tela = "configuracoes"
            st.session_state.menu_aberto = False
            st.rerun()
        if st.button("Compartilhar L.U.C.AI", icon=":material/share:", use_container_width=True, help="Copiar o link oficial da L.U.C.AI"):
            st.session_state.modo_tela = "compartilhar"
            st.session_state.menu_aberto = False
            st.rerun()
        if st.button("Enviar Feedback", icon=":material/rate_review:", use_container_width=True, help="Enviar sugestões ao criador"):
            st.session_state.modo_tela = "feedback"
            st.session_state.menu_aberto = False
            st.rerun()

    st.divider()
    st.caption("Área Restrita (Criador)")
    if st.button("Atender Pedidos de Créditos", icon=":material/forum:", use_container_width=True, help="Responder chats privados e enviar códigos"):
        st.session_state.modo_tela = "atender_pedidos"
        st.session_state.menu_aberto = False
        st.rerun()
    if st.button("Estúdio do Criador", icon=":material/movie_edit:", use_container_width=True, help="Treinamento e roteiros"):
        st.session_state.modo_tela = "estudio"
        st.session_state.menu_aberto = False
        st.rerun()
    if st.button("Banco de Dados", icon=":material/database:", use_container_width=True, help="Memórias globais"):
        st.session_state.modo_tela = "memoria"
        st.session_state.menu_aberto = False
        st.rerun()
    if st.button("Ler Feedbacks", icon=":material/inbox:", use_container_width=True, help="Ler mensagens dos usuários"):
        st.session_state.modo_tela = "ver_feedbacks"
        st.session_state.menu_aberto = False
        st.rerun()
    st.divider()
    st.caption(f"Status: Online • {VERSAO_IA}")
    st.caption("Criado por Luca de Brito Ferreira")

ag_atual = st.session_state.agentes.get(st.session_state.agente_ativo, st.session_state.agentes["padrao"])
badge_ag = f'<span class="badge-v3">AGENTE: {ag_atual["nome"].upper()}</span>' if st.session_state.agente_ativo != "padrao" else ""
pro_ativo = bool(st.session_state.cfg.get("plano_pro_ativo"))
if pro_ativo:
    st.markdown(
        """<style>
        .chip-emblem { background: linear-gradient(135deg, #F59E0B 0%, #D97706 45%, #7C3AED 100%) !important; box-shadow: 0 4px 18px rgba(245, 158, 11, 0.5) !important; }
        .gemini-title { color: #FBBF24 !important; }
        .badge-v3 { background-color: rgba(245, 158, 11, 0.16) !important; color: #FBBF24 !important; border-color: #F59E0B !important; }
        .pro-under-brand { display: inline-block; margin-top: 2px; font-size: 0.72rem; font-weight: 800; letter-spacing: 0.14em; color: #111827; background: linear-gradient(90deg, #FBBF24 0%, #F59E0B 100%); padding: 1px 8px; border-radius: 999px; }
        [data-testid='stChatMessage'] { border: 1px solid rgba(245, 158, 11, 0.35) !important; }
        </style>""",
        unsafe_allow_html=True
    )
selo_pro_baixo = '<div><span class="pro-under-brand">PRO</span></div>' if pro_ativo else ""
pro_ativo = bool(st.session_state.cfg.get("plano_pro_ativo"))
if pro_ativo:
    st.markdown(
        """<style>
        .chip-emblem { background: linear-gradient(135deg, #F59E0B 0%, #D97706 45%, #7C3AED 100%) !important; box-shadow: 0 4px 18px rgba(245, 158, 11, 0.5) !important; }
        .gemini-title { color: #FBBF24 !important; }
        .badge-v3 { background-color: rgba(245, 158, 11, 0.16) !important; color: #FBBF24 !important; border-color: #F59E0B !important; }
        .pro-under-brand { display: inline-block; margin-top: 2px; font-size: 0.72rem; font-weight: 800; letter-spacing: 0.14em; color: #111827; background: linear-gradient(90deg, #FBBF24 0%, #F59E0B 100%); padding: 1px 8px; border-radius: 999px; }
        [data-testid='stChatMessage'] { border: 1px solid rgba(245, 158, 11, 0.35) !important; }
        </style>""",
        unsafe_allow_html=True
    )
selo_pro_baixo = '<div><span class="pro-under-brand">PRO</span></div>' if pro_ativo else ""
header_html = (
    '<div class="gemini-header">'
    '<div class="chip-emblem">'
    '<svg width="28" height="28" viewBox="0 0 24 24" fill="none">'
    '<rect x="6" y="6" width="12" height="12" rx="2.5" stroke="#00F3FF" stroke-width="2"/>'
    '<rect x="9.5" y="9.5" width="5" height="5" rx="1" fill="#00F3FF"/>'
    '<path d="M9 2V5M15 2V5M9 19V22M15 19V22M2 9H5M2 15H5M19 9H22M19 15H22" stroke="#00F3FF" stroke-width="2" stroke-linecap="round"/>'
    '</svg></div><div>'
    f'<div><span class="gemini-title">{ag_atual["nome"]}</span><span class="gemini-sigla">- Logica Unificada de Conhecimento e Acao Inteligente</span><span class="badge-v3">{VERSAO_IA}</span>{badge_ag}</div>'
    f'{selo_pro_baixo}'
    f'<div class="gemini-subtitle">{ag_atual["descricao"]}</div>'
    '</div></div>'
)
st.markdown(header_html, unsafe_allow_html=True)
c_mod, c_rac, c_acoes = st.columns((0.34, 0.34, 0.32))
with c_mod:
    motores = (
        ("L.U.C.AI Rápido", "L.U.C.AI Padrão", "L.U.C.AI Raciocínio", "L.U.C.AI Pro")
        if st.session_state.cfg.get("plano_pro_ativo")
        else ("L.U.C.AI Rápido", "L.U.C.AI Padrão", "L.U.C.AI Raciocínio")
    )
    atual_m = st.session_state.cfg.get("motor_modelo", "L.U.C.AI Padrão")
    if atual_m not in motores:
        atual_m = "L.U.C.AI Padrão"
    escolha_m = st.selectbox(
        "Seletor de Modelo",
        motores,
        index=motores.index(atual_m),
        key="top_model_switcher"
    )
    if escolha_m != atual_m:
        st.session_state.cfg["motor_modelo"] = escolha_m
        salvar_estado_conta_nuvem()

with c_rac:
    niveis = ("Rápido / Instantâneo", "Equilibrado", "Profundo / Pensamento Estendido")
    atual_n = st.session_state.cfg.get("nivel_raciocinio", "Equilibrado")
    escolha_n = st.selectbox(
        "Nível de Raciocínio",
        niveis,
        index=niveis.index(atual_n) if atual_n in niveis else 1,
        key="top_reasoning_level"
    )
    if escolha_n != atual_n:
        st.session_state.cfg["nivel_raciocinio"] = escolha_n
        salvar_estado_conta_nuvem()

with c_acoes:
    st.caption("Ações de Sessão")
    b_nova, b_exp, b_link = st.columns(3)
    if b_nova.button("", icon=":material/add_comment:", key="hdr_new", help="Nova Conversa", use_container_width=True):
        criar_nova_conversa()
        st.rerun()
    conv_exp = st.session_state.conversas[st.session_state.conversa_atual]
    texto_export = "\n\n".join([f"**{m['role']}**: {m['content']}" for m in conv_exp["mensagens"]])
    b_exp.download_button(
        "",
        data=texto_export.encode("utf-8"),
        file_name="conversa_lucai.md",
        mime="text/markdown",
        icon=":material/download:",
        key="hdr_export",
        help="Exportar Chat",
        use_container_width=True
    )
    if b_link.button("", icon=":material/share:", key="hdr_share", help="Compartilhar Link", use_container_width=True):
        st.session_state.modo_tela = "compartilhar"
        st.rerun()

with st.popover("Modos de Ação", icon=":material/tune:"):
    st.session_state.cfg["web_ativa"] = st.toggle("Pesquisa Web", value=bool(st.session_state.cfg["web_ativa"]))
    st.session_state.cfg["modo_agente_autonomo"] = st.toggle(
        "Modo Agente Autônomo",
        value=bool(st.session_state.cfg.get("modo_agente_autonomo", False))
    )
    st.session_state.cfg["arq_ativo"] = st.toggle("Transcrição de Áudio", value=bool(st.session_state.cfg["arq_ativo"]))
    st.session_state.cfg["cod_ativo"] = st.toggle("Análise de Código", value=bool(st.session_state.cfg["cod_ativo"]))

if st.session_state.modo_tela != "chat":
    if st.button("Voltar ao Chat", icon=":material/arrow_back:", help="Voltar para a conversa"):
        st.session_state.modo_tela = "chat"
        st.rerun()

if st.session_state.modo_tela == "chat":
    conv = st.session_state.conversas[st.session_state.conversa_atual]
    ag_conv = st.session_state.agentes.get(conv.get("agente_id", "padrao"), st.session_state.agentes["padrao"])
    for msg in conv["mensagens"]:
        with st.chat_message(msg["role"], avatar=ag_conv["icone"] if msg["role"] == "assistant" else ":material/person:"):
            texto_msg = str(msg.get("content") or "").strip()
            texto_msg = re.sub(r"<think>.*?</think>", "", texto_msg, flags=re.DOTALL).strip()
            st.markdown(texto_msg if texto_msg else "_(Resposta vazia recebida. Tente perguntar novamente.)_")

    with st.expander("Atalhos Rápidos (Digite /comando + seu texto)", expanded=False, icon=":material/bolt:"):
        cols_at = st.columns(3)
        lista_cmds = list(st.session_state.cfg["atalhos"].items())
        for idx, (cmd, desc) in enumerate(lista_cmds):
            cols_at[idx % 3].markdown(f"**`{cmd}`** — {desc[:34]}...")
        tem_acesso_pro = bool(
        st.session_state.cfg.get("plano_pro_ativo")
        or st.session_state.cfg.get("membro_equipe_ativo")
    )
    if tem_acesso_pro:
        with st.expander("Biblioteca de Prompts Prontos (Pro / Membro)", expanded=False, icon=":material/auto_stories:"):
            cols_bp = st.columns(2)
            for idx, (titulo_bp, texto_bp) in enumerate(BIBLIOTECA_PROMPTS.items()):
                if cols_bp[idx % 2].button(titulo_bp, key=f"bp_{idx}", use_container_width=True):
                    st.session_state.cfg["canvas_conteudo"] = texto_bp
                    st.session_state.cfg["canvas_aberto"] = True
                    salvar_estado_conta_nuvem()
                    st.rerun()

        st.session_state.cfg["canvas_aberto"] = st.toggle(
            "Canvas / Editor Lado a Lado",
            value=bool(st.session_state.cfg.get("canvas_aberto", False))
        )
        if st.session_state.cfg["canvas_aberto"]:
            col_cv1, col_cv2 = st.columns(2)
            texto_cv = col_cv1.text_area(
                "Texto ou código no Canvas",
                value=st.session_state.cfg.get("canvas_conteudo", ""),
                height=240,
                key="editor_canvas_txt"
            )
            trecho_cv = col_cv2.text_input(
                "Trecho específico para alterar (opcional)",
                key="editor_canvas_trecho"
            )
            pedido_cv = col_cv2.text_area(
                "O que mudar nesse trecho ou no documento?",
                height=110,
                key="editor_canvas_pedido"
            )
            if col_cv2.button("Aplicar alteração com a IA", icon=":material/edit_note:", type="primary", use_container_width=True):
                if pedido_cv.strip():
                    st.session_state.cfg["canvas_conteudo"] = texto_cv
                    alvo = f"Trecho alvo:\n{trecho_cv.strip()}\n\n" if trecho_cv.strip() else ""
                    prompt_cv = (
                        f"Edite o documento do Canvas mantendo o restante intacto.\n"
                        f"{alvo}Instrução: {pedido_cv.strip()}\n\nDocumento atual:\n{texto_cv}"
                    )
                    with st.spinner("Editando no Canvas..."):
                        processar_envio_publico(prompt_cv)
                    st.rerun()        

    if prompt_pub := st.chat_input(
        f"Envie uma mensagem para {ag_conv['nome']}...",
        accept_file="multiple",
        file_type=["txt", "md", "py", "csv", "json"],
        accept_audio=True,
        audio_sample_rate=16000
    ):
        texto_final = (prompt_pub.text or "").strip()
        arquivos_enviados = getattr(prompt_pub, "files", None) or []
        if arquivos_enviados:
            conteudo_anexos = extrair_texto_anexos(arquivos_enviados)
            st.session_state.cfg["base_conhecimento"] = conteudo_anexos
            if not texto_final:
                texto_final = "Analise os arquivos anexados e resuma os pontos principais."
        if prompt_pub.audio is not None:
            with st.spinner("Transcrevendo áudio..."):
                texto_audio = transcrever_audio(prompt_pub.audio)
            texto_final = f"{texto_final} {texto_audio}".strip() if texto_final else texto_audio
        if texto_final:
            with st.spinner("Pensando..."):
                processar_envio_publico(texto_final)
            st.rerun()

elif st.session_state.modo_tela == "pedir_creditos":
    telas_extras.exibir_tela_pedir_creditos(obter_data_hora_atual)
elif st.session_state.modo_tela == "atender_pedidos":
    telas_extras.exibir_tela_atender_pedidos(SENHA_CRIADOR, obter_data_hora_atual)
elif st.session_state.modo_tela == "criar_agente":
    st.subheader(":material/smart_toy: Criar Novo Agente Personalizado")
    st.caption("Crie seu próprio bot especializado (como os GPTs personalizados) dando um nome, ícone e instruções de comportamento.")
    icones_disponiveis = {
        "Robô / Assistente": ":material/smart_toy:",
        "Cérebro / Chip": ":material/memory:",
        "Estudos / Escola": ":material/school:",
        "Programação / Código": ":material/code:",
        "Vídeo / Cinema": ":material/movie:",
        "Negócios / Finanças": ":material/trending_up:",
        "Escrita / Redação": ":material/edit_note:",
        "Jogos / Games": ":material/sports_esports:",
        "Culinária / Receitas": ":material/restaurant:",
        "Saúde / Bem-estar": ":material/fitness_center:"
    }
    with st.form("form_criar_agente"):
        nome_ag = st.text_input("Nome do Agente:", placeholder="Ex: Professor de Inglês, Consultor Gamer, Chef de Cozinha...")
        escolha_icone = st.selectbox("Escolha um ícone:", list(icones_disponiveis.keys()))
        desc_ag = st.text_input("Descrição curta:", placeholder="Ex: Me ajuda a praticar inglês conversando no dia a dia.")
        inst_ag = st.text_area(
            "Instruções do Agente (Como ele deve agir e responder):",
            height=140,
            placeholder="Ex: Você é um professor de inglês nativo. Responda sempre em inglês e coloque a tradução em português logo abaixo, corrigindo meus erros com educação."
        )
        if st.form_submit_button("Criar Agente e Conversar Agora", icon=":material/check_circle:", type="primary"):
            if nome_ag.strip() and inst_ag.strip():
                novo_id = f"custom_{str(uuid.uuid4())[:6]}"
                st.session_state.agentes[novo_id] = {
                    "nome": nome_ag.strip(),
                    "icone": icones_disponiveis[escolha_icone],
                    "descricao": desc_ag.strip() or f"Agente personalizado: {nome_ag.strip()}",
                    "instrucoes": inst_ag.strip()
                }
                criar_nova_conversa(novo_id)
                st.rerun()
            else:
                st.error("Preencha pelo menos o **Nome do Agente** e as **Instruções**.", icon=":material/error:")
elif st.session_state.modo_tela == "creditos":
    telas_extras.exibir_tela_creditos(obter_creditos, alterar_creditos, SENHA_CRIADOR)
elif st.session_state.modo_tela == "configuracoes":
    st.subheader(":material/settings: Configurações Completas")
    aba_conta, aba_acc, aba_ia = st.tabs(["Conta na Nuvem", "Acessibilidade", "Preferências da IA"])

    with aba_conta:
        if st.session_state.usuario_logado:
            st.success(
                f"Conectado como **@{st.session_state.usuario_logado}** • "
                f"Créditos salvos: **{obter_creditos()}** • "
                f"Conversas salvas: **{len(st.session_state.conversas)}**",
                icon=":material/cloud_done:"
            )
            c_sync, c_sair = st.columns(2)
            if c_sync.button("Salvar Agora na Nuvem", icon=":material/cloud_upload:", use_container_width=True, type="primary"):
                with st.spinner("Sincronizando com o GitHub..."):
                    ok = salvar_estado_conta_nuvem()
                if ok:
                    st.success("Créditos, chats, agentes e acessibilidade salvos na nuvem!", icon=":material/check_circle:")
            if c_sair.button("Sair da Conta", icon=":material/logout:", use_container_width=True):
                salvar_estado_conta_nuvem()
                cookies.remove("lucai_token")
                st.session_state.usuario_logado = None
                st.session_state.usuario_senha_hash = None
                st.session_state.usuario_token_sessao = None
                if "tok" in st.query_params:
                    del st.query_params["tok"]
                st.rerun()
        else:
            st.info("Crie ou entre na sua conta para salvar créditos, conversas e agentes no GitHub mesmo se o site reiniciar ou abrir em outra aba.", icon=":material/cloud:")
            c_criar, c_entrar = st.columns(2)
            with c_criar:
                with st.form("form_criar_conta_nuvem"):
                    st.markdown("##### Criar Conta")
                    novo_user = st.text_input("Nome de usuário (sem espaços):", key="cad_user")
                    nova_senha = st.text_input("Senha (mínimo 4 caracteres):", type="password", key="cad_pwd")
                    if st.form_submit_button("Criar Conta na Nuvem", icon=":material/person_add:", type="primary", use_container_width=True):
                        u = re.sub(r"[^a-z0-9_.-]", "", novo_user.strip().lower())
                        if len(u) < 3 or len(nova_senha) < 4:
                            st.error("Use ao menos 3 caracteres no usuário e 4 na senha.", icon=":material/error:")
                        elif _buscar_conta_na_nuvem(u) is not None:
                            st.error("Esse usuário já existe. Use o formulário de entrar ao lado.", icon=":material/error:")
                        else:
                            st.session_state.usuario_logado = u
                            st.session_state.usuario_senha_hash = _hash_senha(nova_senha)
                            st.session_state.usuario_token_sessao = uuid.uuid4().hex
                            cookies.set("lucai_token", st.session_state.usuario_token_sessao, max_age=60 * 60 * 24 * 30)
                            st.query_params["tok"] = st.session_state.usuario_token_sessao
                            with st.spinner("Criando conta na nuvem..."):
                                salvar_estado_conta_nuvem()
                            st.success(f"Conta @{u} criada e salva na nuvem!", icon=":material/check_circle:")
                            st.rerun()
            with c_entrar:
                with st.form("form_entrar_conta_nuvem"):
                    st.markdown("##### Entrar na Conta")
                    login_user = st.text_input("Nome de usuário:", key="log_user")
                    login_senha = st.text_input("Senha:", type="password", key="log_pwd")
                    if st.form_submit_button("Entrar e Restaurar Dados", icon=":material/login:", use_container_width=True):
                        u = re.sub(r"[^a-z0-9_.-]", "", login_user.strip().lower())
                        dados_conta = _buscar_conta_na_nuvem(u)
                        if not dados_conta or dados_conta.get("senha_hash") != _hash_senha(login_senha):
                            st.error("Usuário ou senha incorretos.", icon=":material/error:")
                        else:
                            aplicar_dados_conta(u, dados_conta)
                            if not st.session_state.usuario_token_sessao:
                                st.session_state.usuario_token_sessao = uuid.uuid4().hex
                                salvar_estado_conta_nuvem()
                            cookies.set("lucai_token", st.session_state.usuario_token_sessao, max_age=60 * 60 * 24 * 30)
                            st.query_params["tok"] = st.session_state.usuario_token_sessao
                            st.success(f"Bem-vindo de volta, @{u}! Créditos e chats restaurados.", icon=":material/check_circle:")
                            st.rerun()

    with aba_acc:
        acc_atual = st.session_state.acessibilidade
        escala = st.slider("Tamanho do texto (%)", min_value=90, max_value=140, step=5, value=int(acc_atual["escala_fonte"]))
        contraste = st.toggle("Modo alto contraste (fundo preto e bordas ciano)", value=bool(acc_atual["alto_contraste"]))
        espacamento = st.toggle("Espaçamento ampliado para leitura", value=bool(acc_atual["espacamento_leitura"]))
        sem_anim = st.toggle("Reduzir animações e efeitos de brilho", value=bool(acc_atual["reduzir_animacoes"]))
        foco = st.toggle("Destaque de foco para navegação por teclado", value=bool(acc_atual["foco_visivel"]))
        if st.button("Aplicar Acessibilidade", icon=":material/accessibility_new:", type="primary"):
            st.session_state.acessibilidade = {
                "escala_fonte": escala,
                "alto_contraste": contraste,
                "espacamento_leitura": espacamento,
                "reduzir_animacoes": sem_anim,
                "foco_visivel": foco
            }
            salvar_estado_conta_nuvem()
            st.success("Opções de acessibilidade aplicadas!", icon=":material/check_circle:")
            st.rerun()

    with aba_ia:
        cfg_atual = st.session_state.cfg
        tons = ("Casual e Amigável", "Profissional e Direto", "Didático e Paciente", "Criativo e Divertido")
        tamanhos = ("Curto", "Equilibrado", "Detalhado")
        tom = st.selectbox("Tom de voz", tons, index=tons.index(cfg_atual["tom_voz"]) if cfg_atual["tom_voz"] in tons else 0)
        tamanho = st.selectbox("Tamanho das respostas", tamanhos, index=tamanhos.index(cfg_atual["tamanho"]) if cfg_atual["tamanho"] in tamanhos else 1)
        temp = st.slider("Criatividade (temperatura)", 0.0, 1.0, float(cfg_atual["temperatura"]), 0.1)
        prompt_extra = st.text_area("Instruções extras pessoais:", value=cfg_atual["system_prompt"])
        anonimo = st.toggle("Modo anônimo (não renomear títulos das conversas)", value=bool(cfg_atual["modo_anonimo"]))
        if st.button("Salvar Preferências da IA", icon=":material/save:", type="primary"):
            st.session_state.cfg.update({
                "tom_voz": tom,
                "tamanho": tamanho,
                "temperatura": temp,
                "system_prompt": prompt_extra,
                "modo_anonimo": anonimo
            })
            salvar_estado_conta_nuvem()
            st.success("Preferências salvas!", icon=":material/check_circle:")
            st.rerun()

elif st.session_state.modo_tela == "compartilhar":
    st.subheader(":material/share: Compartilhar L.U.C.AI")
    st.code("https://lucaioficial.streamlit.app/", language="text")

elif st.session_state.modo_tela == "feedback":
    st.subheader(":material/rate_review: Enviar Feedback")
    with st.form("form_feedback"):
        autor_fb = st.text_input("Seu nome (opcional):")
        msg_fb = st.text_area("Sua mensagem:")
        if st.form_submit_button("Enviar Feedback", icon=":material/send:"):
            if msg_fb.strip():
                with st.spinner("Enviando feedback online..."):
                    ok = nuvem_db.salvar_feedback(autor_fb.strip() or "Anônimo", msg_fb.strip(), obter_data_hora_atual())
                if ok:
                    st.success("Feedback enviado e salvo online com sucesso!", icon=":material/check_circle:")

elif st.session_state.modo_tela == "ver_feedbacks":
    st.subheader(":material/inbox: Feedbacks Recebidos Online (Acesso Restrito)")
    if telas_extras.verificar_acesso_criador(SENHA_CRIADOR, "pwd_fb"):
        with st.spinner("Carregando feedbacks da nuvem..."):
            lista_fb = nuvem_db.listar_feedbacks()
        if not lista_fb:
            st.info("Nenhum feedback recebido ainda.", icon=":material/info:")
        for fid, fautor, fmsg, fdata in lista_fb:
            c_f1, c_f2 = st.columns((0.88, 0.12))
            c_f1.markdown(f"**#{fid} • {fautor}** *({fdata})*")
            c_f1.info(fmsg)
            if c_f2.button("", icon=":material/delete:", key=f"del_fb_{fid}", help="Apagar este feedback"):
                nuvem_db.excluir_feedback(fid)
                st.rerun()

elif st.session_state.modo_tela == "estudio":
    st.subheader(":material/movie_edit: Estúdio do Criador (Acesso Restrito)")
    if telas_extras.verificar_acesso_criador(SENHA_CRIADOR, "pwd_est"):
        st.success("Acesso autorizado, Luca!", icon=":material/check_circle:")
        if "hist_copiloto" not in st.session_state:
            st.session_state.hist_copiloto = []
        for msg in st.session_state.hist_copiloto:
            with st.chat_message(msg["role"], avatar=":material/movie_edit:" if msg["role"] == "assistant" else ":material/person:"):
                st.markdown(msg["content"])
        if prompt_yt := st.chat_input("Peça roteiros ou salve na memória...", key="in_yt"):
            st.session_state.hist_copiloto.append({"role": "user", "content": prompt_yt})
            mems_nuvem = nuvem_db.ler_memorias_globais() or banco_memoria.buscar_todas_notas()
            inst_yt = f"Você é a L.U.C.AI ({VERSAO_IA}) operando para o criador Luca Legal. Se pedir para salvar/lembrar algo, inclua no final: [SALVAR_MEMORIA: texto]. DNA: {ler_dna_criador()}. MEMÓRIAS: {mems_nuvem}"
            resp = gerar_resposta(prompt_yt, st.session_state.hist_copiloto[:-1], inst_yt, 0.7)
            match = re.search(r"\[SALVAR_MEMORIA:\s*(.*?)\]", resp, re.DOTALL)
            if match:
                txt = match.group(1).strip()
                nuvem_db.salvar_memoria_global("Atualização via Chat", txt)
                resp = re.sub(r"\[SALVAR_MEMORIA:.*?\]", "", resp, flags=re.DOTALL).strip() + f"\n\n*Salvo na nuvem:* `{txt}`"
            st.session_state.hist_copiloto.append({"role": "assistant", "content": resp})
            st.rerun()
elif st.session_state.modo_tela == "estudio_pro":
    st.subheader(":material/workspace_premium: Estúdio Pro")
    if not st.session_state.cfg.get("plano_pro_ativo"):
        saldo_pro = obter_creditos()
        st.info(
            f"Desbloqueie o **L.U.C.AI Pro** (visual dourado/violeta com selo **PRO** abaixo do nome, "
            f"prioridade nos maiores modelos, janela de memória ampliada e controles exclusivos) "
            f"por **550 créditos**. Saldo atual: **{saldo_pro} créditos**.",
            icon=":material/lock:"
        )
        if st.button(
            "Desbloquear L.U.C.AI Pro (550 créditos)",
            icon=":material/workspace_premium:",
            type="primary",
            disabled=(saldo_pro < 550)
        ):
            st.session_state.creditos_sessao = saldo_pro - 550
            st.session_state.cfg["plano_pro_ativo"] = True
            st.session_state.cfg["motor_modelo"] = "L.U.C.AI Pro"
            st.session_state.efeito_estrelas = True
            salvar_estado_conta_nuvem()
            st.success("L.U.C.AI Pro desbloqueado permanentemente na sua conta!", icon=":material/check_circle:")
            st.rerun()
        if saldo_pro < 550:
            st.caption(f"Faltam **{550 - saldo_pro} créditos**. Peça um código gratuito ao criador na aba **Pedir Créditos (Chat Privado)**.")
    else:
        st.success("Modo **L.U.C.AI Pro** ativo na sua conta.", icon=":material/verified:")
        estilos_pro = ("Executivo", "Técnico Profundo", "Criativo de Alto Impacto", "Didático Completo")
        estilo_atual = st.session_state.cfg.get("pro_estilo_resposta", "Executivo")
        novo_estilo = st.selectbox(
            "Estilo de saída Pro",
            estilos_pro,
            index=estilos_pro.index(estilo_atual) if estilo_atual in estilos_pro else 0
        )
        nova_janela = st.slider(
            "Memória de contexto Pro (mensagens)",
            min_value=12,
            max_value=30,
            value=int(st.session_state.cfg.get("pro_contexto_extra", 20))
        )
        auto_rev = st.toggle(
            "Auto-revisão antes de responder",
            value=bool(st.session_state.cfg.get("pro_auto_revisao", True))
        )
        if st.button("Salvar ajustes do Estúdio Pro", icon=":material/save:", type="primary"):
            st.session_state.cfg["pro_estilo_resposta"] = novo_estilo
            st.session_state.cfg["pro_contexto_extra"] = nova_janela
            st.session_state.cfg["pro_auto_revisao"] = auto_rev
            salvar_estado_conta_nuvem()
            st.success("Ajustes do Estúdio Pro salvos!", icon=":material/check_circle:")
            st.rerun()
            
elif st.session_state.modo_tela == "modo_membro":
    st.subheader(":material/groups: Equipe L.U.C.AI (Modo Membro)")
    cfg_m = st.session_state.cfg
    if not cfg_m.get("membro_equipe_ativo"):
        saldo_m = obter_creditos()
        st.info(
            f"Entre para a equipe de desenvolvimento da **L.U.C.AI**: acompanhe novidades, "
            f"ative opções de desenvolvedor e participe dos bastidores. "
            f"Requisitos: **3.500 créditos** (saldo atual: **{saldo_m}**) e **inscrição no canal oficial**.",
            icon=":material/verified_user:"
        )
        st.link_button(
            "1. Abrir canal oficial do Luca no YouTube",
            "http://www.youtube.com/@lucalegalproducoes",
            icon=":material/smart_display:",
            use_container_width=True
        )
        handle_yt = st.text_input(
            "2. Seu @ do YouTube usado na inscrição:",
            value=cfg_m.get("membro_canal_handle", ""),
            placeholder="Ex: @seucanal"
        )
        marcou_inscrito = st.checkbox(
            "Confirmo que me inscrevi no canal oficial @lucalegalproducoes",
            value=bool(cfg_m.get("membro_inscrito_confirmado", False))
        )
        if handle_yt.strip() != cfg_m.get("membro_canal_handle", "") or marcou_inscrito != bool(cfg_m.get("membro_inscrito_confirmado", False)):
            st.session_state.cfg["membro_canal_handle"] = handle_yt.strip()
            st.session_state.cfg["membro_inscrito_confirmado"] = bool(marcou_inscrito and handle_yt.strip().startswith("@"))
            salvar_estado_conta_nuvem()
        pode_ativar = (
            saldo_m >= 3500
            and marcou_inscrito
            and handle_yt.strip().startswith("@")
            and len(handle_yt.strip()) >= 4
        )
        if st.button(
            "3. Ativar Modo Membro (3.500 créditos)",
            icon=":material/groups:",
            type="primary",
            disabled=not pode_ativar
        ):
            st.session_state.creditos_sessao = saldo_m - 3500
            st.session_state.cfg["membro_equipe_ativo"] = True
            st.session_state.cfg["membro_inscrito_confirmado"] = True
            st.session_state.cfg["membro_canal_handle"] = handle_yt.strip()
            st.session_state.efeito_estrelas = True
            salvar_estado_conta_nuvem()
            st.success("Bem-vindo à Equipe L.U.C.AI!", icon=":material/check_circle:")
            st.rerun()
        if not pode_ativar:
            st.caption("Para liberar o botão: tenha pelo menos **3.500 créditos**, informe seu **@handle** começando com `@` e marque a confirmação de inscrição.")
    else:
        st.success(f"Membro ativo na Equipe L.U.C.AI ({cfg_m.get('membro_canal_handle')}).", icon=":material/verified:")
        st.markdown("##### Roadmap e desenvolvimento")
        st.write(nuvem_db.ler_memorias_globais() or "Nenhuma nota de desenvolvimento publicada ainda.")
        st.markdown("##### Funções de desenvolvedor")
        dev_mod = st.toggle(
            "Exibir motor e nível de raciocínio ativos no topo do chat",
            value=bool(cfg_m.get("dev_mostrar_modelo_ativo", False))
        )
        dev_dbg = st.toggle(
            "Exibir resumo técnico do estado da sessão",
            value=bool(cfg_m.get("dev_mostrar_debug_prompt", False))
        )
        if st.button("Salvar funções de desenvolvedor", icon=":material/save:", type="primary"):
            st.session_state.cfg["dev_mostrar_modelo_ativo"] = dev_mod
            st.session_state.cfg["dev_mostrar_debug_prompt"] = dev_dbg
            salvar_estado_conta_nuvem()
            st.success("Preferências de desenvolvedor salvas!", icon=":material/check_circle:")
            st.rerun()
        if dev_dbg:
            st.json({
                "versao": VERSAO_IA,
                "motor_modelo": cfg_m.get("motor_modelo"),
                "nivel_raciocinio": cfg_m.get("nivel_raciocinio"),
                "plano_pro_ativo": cfg_m.get("plano_pro_ativo"),
                "membro_canal_handle": cfg_m.get("membro_canal_handle"),
                "creditos": obter_creditos(),
                "conversas": len(st.session_state.conversas)
            })
elif st.session_state.modo_tela == "area_beta":
    st.subheader(":material/science: Área Beta / Sandbox (Equipe L.U.C.AI)")
    if not st.session_state.cfg.get("membro_equipe_ativo"):
        st.warning("Área exclusiva para membros da **Equipe L.U.C.AI**.", icon=":material/lock:")
    else:
        st.markdown("##### Arquivo de Versões da L.U.C.AI")
        nomes_versoes = list(HISTORICO_VERSOES.keys())
        v_atual = st.session_state.cfg.get("versao_sandbox", "v5.5 (Atual)")
        escolha_v = st.selectbox(
            "Escolha a geração para simular no chat",
            nomes_versoes,
            index=nomes_versoes.index(v_atual) if v_atual in nomes_versoes else len(nomes_versoes) - 1
        )
        st.info(HISTORICO_VERSOES[escolha_v]["resumo"], icon=":material/history:")
        if st.button("Ativar esta geração no chat", icon=":material/play_arrow:", type="primary"):
            st.session_state.cfg["versao_sandbox"] = escolha_v
            salvar_estado_conta_nuvem()
            st.success(f"Modo **{escolha_v}** ativado no chat!", icon=":material/check_circle:")
            st.rerun()

        st.markdown("##### Laboratório de Prompts Experimentais")
        prompt_exp = st.text_area("Teste um prompt experimental direto no chat", height=110, key="sandbox_prompt")
        if st.button("Rodar no Sandbox", icon=":material/bolt:"):
            if prompt_exp.strip():
                with st.spinner("Testando no Sandbox..."):
                    processar_envio_publico(prompt_exp.strip())
                st.session_state.modo_tela = "chat"
                st.rerun()

        st.markdown("##### Votar nas próximas funções")
        opcoes_voto = (
            "Exportar Canvas em PDF",
            "Comparador de 2 modelos lado a lado",
            "Histórico de versões dentro do próprio Canvas",
            "Atalhos de voz personalizados"
        )
        escolha_voto = st.radio("Qual função deve entrar na v5.6?", opcoes_voto)
        if st.button("Registrar voto da equipe", icon=":material/how_to_vote:"):
            autor_v = st.session_state.cfg.get("membro_canal_handle") or st.session_state.usuario_logado or "Membro"
            if nuvem_db.salvar_memoria_global("Voto Beta", f"{autor_v} votou em: {escolha_voto}"):
                st.success("Voto registrado na nuvem!", icon=":material/check_circle:")
                
elif st.session_state.modo_tela == "memoria":
    st.subheader(":material/database: Banco de Dados Online (Acesso Restrito)")
    if telas_extras.verificar_acesso_criador(SENHA_CRIADOR, "pwd_mem"):
        cat = st.selectbox("Categoria", ("Novidade", "Produto/Link", "Informação Geral", "Regra de Resposta"))
        nota = st.text_area("O que a L.U.C.AI deve memorizar online?")
        if st.button("Salvar Online", icon=":material/cloud_upload:"):
            if nota.strip():
                with st.spinner("Salvando na nuvem..."):
                    ok = nuvem_db.salvar_memoria_global(cat, nota)
                if ok:
                    st.success("Salvo online com sucesso!", icon=":material/check_circle:")
                    st.rerun()
        st.info(nuvem_db.ler_memorias_globais() or "Nenhuma memória extra salva online.")
