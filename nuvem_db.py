import json
import base64
import urllib.request
import urllib.error
import streamlit as st

ARQUIVO_NUVEM = "dados_online.json"

def _dados_padrao():
    return {
        "feedbacks": [],
        "codigos": {},
        "memorias": [],
        "chats_privados": {},
        "contas": {}
    }

def _config_github():
    token = st.secrets.get("GITHUB_TOKEN", "").strip()
    repo = st.secrets.get("GITHUB_REPO", "").strip()
    if "/" in repo and "http" in repo:
        partes = [p for p in repo.split("/") if p]
        if len(partes) >= 2:
            repo = f"{partes[-2]}/{partes[-1]}"
    return token, repo

def _montar_url(repo):
    dominio = ".".join(["api", "github", "com"])
    return f"https://{dominio}/repos/{repo}/contents/{ARQUIVO_NUVEM}"

def carregar_tudo():
    token, repo = _config_github()
    if not token or not repo:
        return _dados_padrao(), None
    url = _montar_url(repo)
    req = urllib.request.Request(url, headers={
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "LUCAI-App"
    })
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            info = json.loads(resp.read().decode("utf-8"))
            conteudo_b64 = info.get("content", "")
            sha = info.get("sha")
            texto = base64.b64decode(conteudo_b64).decode("utf-8")
            dados = json.loads(texto)
            for chave, padrao in _dados_padrao().items():
                if chave not in dados:
                    dados[chave] = padrao
            return dados, sha
    except Exception:
        return _dados_padrao(), None

def salvar_tudo(dados, sha=None):
    token, repo = _config_github()
    if not token or not repo:
        st.error("GITHUB_TOKEN ou GITHUB_REPO vazios nos Secrets.", icon=":material/error:")
        return False
    url = _montar_url(repo)
    texto_json = json.dumps(dados, ensure_ascii=False, indent=2)
    conteudo_b64 = base64.b64encode(texto_json.encode("utf-8")).decode("utf-8")
    payload = {
        "message": "Atualizacao automatica L.U.C.AI",
        "content": conteudo_b64
    }
    if sha:
        payload["sha"] = sha
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="PUT",
        headers={
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "LUCAI-App"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=8):
            return True
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode("utf-8", errors="ignore")
        st.error(f"Erro GitHub ({e.code}) em '{repo}': {detalhe[:160]}", icon=":material/error:")
        return False
    except Exception as e:
        st.error(f"Erro de conexão: {e}", icon=":material/error:")
        return False

def salvar_conta_usuario(usuario, dados_conta):
    dados, sha = carregar_tudo()
    pacote = json.loads(dados_conta) if isinstance(dados_conta, str) else dados_conta
    dados["contas"][usuario.strip().lower()] = pacote
    return salvar_tudo(dados, sha)

def carregar_conta_usuario(usuario):
    dados, _ = carregar_tudo()
    return dados["contas"].get(usuario.strip().lower())

def buscar_conta_por_token(token_sessao):
    if not token_sessao:
        return None, None
    dados, _ = carregar_tudo()
    for nome_usuario, info in dados.get("contas", {}).items():
        if isinstance(info, dict) and info.get("token_sessao") == token_sessao:
            return nome_usuario, info
    return None, None

def salvar_feedback(autor, mensagem, data_str):
    dados, sha = carregar_tudo()
    novo_id = len(dados["feedbacks"]) + 1
    dados["feedbacks"].insert(0, {"id": novo_id, "autor": autor, "mensagem": mensagem, "data": data_str})
    return salvar_tudo(dados, sha)

def listar_feedbacks():
    dados, _ = carregar_tudo()
    return [(f.get("id", 0), f.get("autor", "Anônimo"), f.get("mensagem", ""), f.get("data", "")) for f in dados["feedbacks"]]

def excluir_feedback(fid):
    dados, sha = carregar_tudo()
    dados["feedbacks"] = [f for f in dados["feedbacks"] if f.get("id") != fid]
    return salvar_tudo(dados, sha)

def criar_codigo_credito(codigo, valor):
    dados, sha = carregar_tudo()
    dados["codigos"][codigo] = {"valor": int(valor), "usado": 0}
    return salvar_tudo(dados, sha)

def resgatar_codigo_credito(codigo):
    dados, sha = carregar_tudo()
    item = dados["codigos"].get(codigo)
    if not item:
        return "invalido", 0
    if item.get("usado", 0) == 1:
        return "usado", 0
    item["usado"] = 1
    salvar_tudo(dados, sha)
    return "ok", int(item.get("valor", 0))

def salvar_memoria_global(categoria, nota):
    dados, sha = carregar_tudo()
    dados["memorias"].insert(0, {"categoria": categoria, "nota": nota})
    return salvar_tudo(dados, sha)

def ler_memorias_globais():
    dados, _ = carregar_tudo()
    return "\n".join([f"- [{m.get('categoria', 'Geral')}] {m.get('nota', '')}" for m in dados["memorias"]])

def abrir_ou_criar_chat_privado(nome_real, pin_secreto, apelido=""):
    dados, sha = carregar_tudo()
    chave = f"{nome_real.strip().lower()}_{pin_secreto.strip()}"
    apelido_limpo = apelido.strip()
    nome_exibicao = f"{nome_real.strip()} ({apelido_limpo})" if apelido_limpo else nome_real.strip()
    if chave not in dados["chats_privados"]:
        dados["chats_privados"][chave] = {
            "nome_real": nome_exibicao,
            "apelido": apelido_limpo,
            "pin": pin_secreto.strip(),
            "mensagens": [
                {
                    "remetente": "criador",
                    "texto": f"Olá, **{nome_exibicao}**! Esta é sua conversa privada e exclusiva com o criador **Luca Legal**. Escreva aqui quantos créditos gratuitos você precisa e eu enviarei seu código único aqui mesmo!",
                    "data": "Sistema"
                }
            ]
        }
        salvar_tudo(dados, sha)
    elif apelido_limpo and dados["chats_privados"][chave].get("apelido") != apelido_limpo:
        dados["chats_privados"][chave]["apelido"] = apelido_limpo
        dados["chats_privados"][chave]["nome_real"] = nome_exibicao
        salvar_tudo(dados, sha)
    return chave, dados["chats_privados"][chave]

def enviar_msg_chat_privado(chave_chat, remetente, texto, data_str):
    dados, sha = carregar_tudo()
    if chave_chat not in dados["chats_privados"]:
        return False
    dados["chats_privados"][chave_chat]["mensagens"].append({
        "remetente": remetente,
        "texto": texto,
        "data": data_str
    })
    return salvar_tudo(dados, sha)

def obter_chat_privado(chave_chat):
    dados, _ = carregar_tudo()
    return dados["chats_privados"].get(chave_chat)

def listar_todos_chats_privados():
    dados, _ = carregar_tudo()
    return dados["chats_privados"]

def apagar_chat_privado(chave_chat):
    dados, sha = carregar_tudo()
    if chave_chat in dados["chats_privados"]:
        del dados["chats_privados"][chave_chat]
        return salvar_tudo(dados, sha)
    return False
