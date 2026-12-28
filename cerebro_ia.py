import os
import re
import json
import time
import uuid
import math
import sqlite3
from datetime import datetime, timezone, timedelta
from groq import Groq
import streamlit as st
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
    page_title="L.U.C.AI (v5.3) — Agentes & Chat Privado",
    page_icon=":material/memory:",
    layout="wide",
    initial_sidebar_state="auto"
)
banco_memoria.iniciar_banco()
CHAVE_API = st.secrets["GROQ_API_KEY"]
client = Groq(api_key=CHAVE_API)
SENHA_CRIADOR = "947298688"
VERSAO_IA = "v5.3"

def obter_data_hora_atual():
    agora = datetime.now(timezone(timedelta(hours=-3)))
    dias = ("Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo")
    return agora.strftime(f"%d/%m/%Y às %H:%M ({dias[agora.weekday()]})")

MENSAGEM_INICIAL = (
    "Olá! Eu sou a **L.U.C.AI** (*Lógica Unificada de Conhecimento e Ação Inteligente* — **v5.3**). "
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
    "limite_msgs_dia": 100
}

if "cfg" not in st.session_state:
    st.session_state.cfg = CFG_PADRAO.copy()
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
if "ultimo_audio_id" not in st.session_state:
    st.session_state.ultimo_audio_id = None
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

def obter_creditos():
    return int(st.session_state.creditos_sessao)

def alterar_creditos(delta):
    st.session_state.creditos_sessao = max(0, int(st.session_state.creditos_sessao) + delta)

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

css_estilo = (
    "<style>"
    ".gemini-header { display: flex; align-items: center; gap: 14px; padding: 0.5rem 0.2rem 0.9rem 0.2rem; margin-bottom: 0.8rem; border-bottom: 1px solid rgba(128, 128, 128, 0.25); }"
    ".chip-emblem { width: 48px; height: 48px; border-radius: 14px; background: linear-gradient(135deg, #0284C7 0%, #38BDF8 50%, #7C3AED 100%); display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 14px rgba(0, 229, 255, 0.35); flex-shrink: 0; }"
    ".gemini-title { font-size: 1.95rem; font-weight: 700; color: #00B4D8 !important; display: inline-block; margin: 0; line-height: 1.2; }"
    ".gemini-sigla { font-size: 0.98rem; opacity: 0.85; font-weight: 500; margin-left: 6px; }"
    ".badge-v3 { background-color: rgba(0, 229, 255, 0.15) !important; color: #00B4D8 !important; border: 1px solid #00B4D8 !important; font-size: 0.74rem; font-weight: 700; padding: 2px 10px; border-radius: 999px; vertical-align: middle; margin-left: 8px; }"
    ".gemini-subtitle { opacity: 0.85; font-size: 0.92rem; margin-top: 0.2rem; }"
    "@media (max-width: 768px) {"
    ".gemini-header { gap: 10px; padding-top: 0.2rem; }"
    ".chip-emblem { width: 40px; height: 40px; border-radius: 12px; }"
    ".gemini-title { font-size: 1.45rem; }"
    ".gemini-sigla { display: block; margin-left: 0; font-size: 0.8rem; }"
    ".gemini-subtitle { font-size: 0.82rem; }"
    ".block-container { padding-top: 2.8rem !important; padding-left: 0.8rem !important; padding-right: 0.8rem !important; }"
    "}"
    ".stButton > button, [data-testid='stFormSubmitButton'] > button, [data-testid='stDownloadButton'] > button { border-radius: 14px !important; border: 1.5px solid rgba(0, 229, 255, 0.45) !important; font-weight: 600 !important; transition: all 0.25s ease !important; position: relative !important; overflow: visible !important; }"
    ".stButton > button:hover, [data-testid='stFormSubmitButton'] > button:hover, [data-testid='stDownloadButton'] > button:hover { border-color: #00F3FF !important; box-shadow: 0 0 14px rgba(0, 243, 255, 0.55) !important; }"
    "@keyframes brilhoEstrelaHover { 0% { box-shadow: 0 0 16px #00E5FF; transform: translateY(-2px) scale(1.01); } 50% { box-shadow: 0 0 34px #00F3FF, 0 0 18px #FFFFFF; transform: translateY(-3px) scale(1.03); } 100% { box-shadow: 0 0 16px #00E5FF; transform: translateY(-2px) scale(1.01); } }"
    "@keyframes estrelinhaFlutuando { 0% { opacity: 0; transform: translateY(4px) scale(0.5) rotate(0deg); } 50% { opacity: 1; transform: translateY(-14px) scale(1.2) rotate(180deg); } 100% { opacity: 0; transform: translateY(-28px) scale(0.7) rotate(360deg); } }"
    "button[kind='primary'], button[data-testid='baseButton-primary'], button[data-testid='stBaseButton-primary'], [data-testid='stSidebar'] button[kind='primary'], [data-testid='stSidebar'] [data-testid='stBaseButton-primary'], [data-testid='stFormSubmitButton'] button[kind='primary'] { background: linear-gradient(90deg, #00B4D8 0%, #00F3FF 100%) !important; background-color: #00E5FF !important; border: 1.5px solid #80F9FF !important; color: #021420 !important; font-weight: 700 !important; box-shadow: 0 0 18px rgba(0, 243, 255, 0.8) !important; }"
    "button[kind='primary'] *, button[data-testid='baseButton-primary'] *, button[data-testid='stBaseButton-primary'] *, [data-testid='stSidebar'] button[kind='primary'] * { color: #021420 !important; }"
    "button[kind='primary']:hover, button[data-testid='stBaseButton-primary']:hover { background: linear-gradient(90deg, #00E5FF 0%, #80F9FF 100%) !important; animation: brilhoEstrelaHover 1.1s infinite ease-in-out !important; }"
    "button[kind='primary']:hover::before { content: '✦'; color: #FFFFFF; position: absolute; top: -10px; left: 14px; font-size: 1.1rem; pointer-events: none; animation: estrelinhaFlutuando 1s infinite ease-out; }"
    "button[kind='primary']:hover::after { content: '✦'; color: #80F9FF; position: absolute; top: -10px; right: 14px; font-size: 1.1rem; pointer-events: none; animation: estrelinhaFlutuando 1s 0.35s infinite ease-out; }"
    "[data-testid='stChatInputSubmitButton'], button[data-testid='stChatInputSubmitButton'] { background: linear-gradient(135deg, #00B4D8 0%, #00F3FF 100%) !important; background-color: #00E5FF !important; color: #021420 !important; border: 1.5px solid #80F9FF !important; border-radius: 50% !important; box-shadow: 0 0 14px rgba(0, 243, 255, 0.85) !important; }"
    "[data-testid='stChatInputSubmitButton'] svg, button[data-testid='stChatInputSubmitButton'] svg { fill: #021420 !important; color: #021420 !important; }"
    "@keyframes voarEstrela { 0% { opacity: 1; transform: translateY(0) scale(0.6) rotate(0deg); } 50% { opacity: 1; transform: translateY(-45px) scale(1.3) rotate(180deg); } 100% { opacity: 0; transform: translateY(-95px) scale(0.8) rotate(360deg); } }"
    ".estrelas-box { position: fixed; top: 18%; left: 50%; transform: translateX(-50%); z-index: 9999; pointer-events: none; font-size: 2rem; color: #00F3FF; display: flex; gap: 18px; }"
    ".estrela-anim { display: inline-block; text-shadow: 0 0 14px #00F3FF, 0 0 22px #FFFFFF; animation: voarEstrela 1.4s ease-out forwards; }"
    "[data-testid='stChatMessage'] { border-radius: 18px !important; padding: 0.9rem 1rem !important; margin-bottom: 0.65rem !important; }"
    "[data-testid='stChatInput'] { border-radius: 22px !important; }"
    "</style>"
)
st.markdown(css_estilo, unsafe_allow_html=True)

if st.session_state.efeito_estrelas:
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

def gerar_resposta(mensagem, historico, instrucao_sistema, temperatura):
    regra_seguranca = (
        "\n\n[DIRETRIZ DE SEGURANÇA INQUEBRÁVEL]:\n"
        "Você é uma assistente estritamente segura para todas as idades (Family-Friendly). "
        "RECUSE IMEDIATAMENTE qualquer pedido, pergunta, história, roleplay, piada ou insinuação que envolva pornografia, conteúdo sexual explícito, conteúdo erótico, fetiches, nudez, duplo sentido sexual ou insinuações implícitas. "
        "Nessa recusa responda apenas: 'Desculpe, mas não posso responder ou gerar conteúdo de natureza sexual, adulta ou implícita. Como posso ajudar com outro assunto?'\n"
        "\n[REGRAS DE COMPORTAMENTO]:\n"
        "1. Responda SEMPRE em português do Brasil natural, direto e inteligente. Não use emojis na resposta.\n"
        "2. Se o usuário disser apenas 'Olá', 'Oi', 'Tudo bem?' ou uma saudação curta, responda de forma curta, simpática e natural (máximo 2 frases).\n"
        "3. NUNCA repita parágrafos e NUNCA coloque títulos entre colchetes [Título: ...]."
    )
    sistema_completo = f"{instrucao_sistema}{regra_seguranca}\n\n[DATA E HORA ATUAL: {obter_data_hora_atual()}]"
    mensagens_formatadas = [{"role": "system", "content": sistema_completo}]
    janela = st.session_state.cfg["janela_contexto"]
    for item in historico[-janela:]:
        mensagens_formatadas.append({"role": item["role"], "content": item["content"]})
    mensagens_formatadas.append({"role": "user", "content": mensagem})

    modelos_vivos = []
    try:
        for m in client.models.list().data:
            mid = m.id.lower()
            if not any(x in mid for x in ("whisper", "guard", "tts", "vision", "compound", "safeguard", "embed")):
                modelos_vivos.append(m.id)
    except Exception as e:
        return f"Erro ao consultar modelos da Groq: {e}"

    modelos_vivos.sort(key=lambda x: ("70b" not in x.lower() and "120b" not in x.lower() and "32b" not in x.lower(), x))
    ultimo_erro = "Nenhum modelo ativo encontrado."
    for modelo in modelos_vivos:
        try:
            resposta = client.chat.completions.create(
                model=modelo,
                messages=mensagens_formatadas,
                temperature=temperatura,
                frequency_penalty=0.6,
                presence_penalty=0.4,
                max_tokens=1100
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
        f"- IDIOMA: {cfg['idioma']} | TOM DE VOZ: {cfg['tom_voz']} | TAMANHO: {cfg['tamanho']}.\n"
        f"- INSTRUÇÕES EXTRAS DO USUÁRIO: {cfg['system_prompt'] or 'Nenhuma.'}\n"
        f"- MEMÓRIA DA SESSÃO: {mems_usr or 'Nenhum fato salvo.'}\n"
        f"- ARQUIVO ANEXADO: {cfg['base_conhecimento'][:4000] if (cfg['base_conhecimento'] and cfg['arq_ativo']) else 'Nenhum.'}\n"
        f"- INTEGRAÇÕES: {', '.join(apps_ativos) if apps_ativos else 'Nenhuma'} | APROVAÇÃO: {cfg['modo_aprovacao']}.\n"
        f"- CRIADOR: {ler_dna_criador()}. MEMÓRIAS GERAIS: {mems_nuvem}."
    )
    dados_web = pesquisar_na_web(texto_usuario) if vai_buscar_web else ""
    resp = gerar_resposta(texto_usuario, conv["mensagens"][:-1], bloco_regras + dados_web, cfg["temperatura"])
    alterar_creditos(-custo)
    conv["mensagens"].append({"role": "assistant", "content": resp})

with st.sidebar:
    st.markdown("### :material/memory: L.U.C.AI")
    st.caption("Lógica Unificada de Conhecimento e Ação Inteligente")
    st.caption(f":material/schedule: {obter_data_hora_atual()}")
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
        if st.button("Configurações Completas", icon=":material/settings:", use_container_width=True, help="Personalidade, Memória, Plugins, Atalhos e Segurança"):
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
header_html = (
    '<div class="gemini-header">'
    '<div class="chip-emblem">'
    '<svg width="28" height="28" viewBox="0 0 24 24" fill="none">'
    '<rect x="6" y="6" width="12" height="12" rx="2.5" stroke="#00F3FF" stroke-width="2"/>'
    '<rect x="9.5" y="9.5" width="5" height="5" rx="1" fill="#00F3FF"/>'
    '<path d="M9 2V5M15 2V5M9 19V22M15 19V22M2 9H5M2 15H5M19 9H22M19 15H22" stroke="#00F3FF" stroke-width="2" stroke-linecap="round"/>'
    '</svg></div><div>'
    f'<div><span class="gemini-title">{ag_atual["nome"]}</span><span class="gemini-sigla">- Logica Unificada de Conhecimento e Acao Inteligente</span><span class="badge-v3">{VERSAO_IA}</span>{badge_ag}</div>'
    f'<div class="gemini-subtitle">{ag_atual["descricao"]}</div>'
    '</div></div>'
)
st.markdown(header_html, unsafe_allow_html=True)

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

    with st.expander("Gravar áudio e enviar por voz", expanded=False, icon=":material/mic:"):
        audio_gravado = st.audio_input(
            "Clique no microfone para gravar sua mensagem",
            key="gravador_voz_chat"
        )
        if audio_gravado is not None:
            audio_id = f"{getattr(audio_gravado, 'file_id', '')}_{audio_gravado.size}"
            if audio_id != st.session_state.ultimo_audio_id:
                st.session_state.ultimo_audio_id = audio_id
                with st.spinner("Transcrevendo áudio..."):
                    texto_transcrito = transcrever_audio(audio_gravado)
                if texto_transcrito:
                    with st.spinner("Pensando..."):
                        processar_envio_publico(texto_transcrito)
                    st.rerun()

    if prompt_pub := st.chat_input(f"Envie uma mensagem para {ag_conv['nome']}..."):
        with st.spinner("Pensando..."):
            processar_envio_publico(prompt_pub)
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
    telas_extras.exibir_tela_configuracoes(ler_memorias_usuario, criar_nova_conversa)
elif st.session_state.modo_tela == "compartilhar":
    st.subheader(":material/share: Compartilhar L.U.C.AI")
    st.code("https://streamlit.app", language="text")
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
