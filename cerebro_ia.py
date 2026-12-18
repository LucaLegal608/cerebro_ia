import json
import base64
import urllib.request
import urllib.error
import streamlit as st

ARQUIVO_NUVEM = "dados_online.json"

def _dados_padrao():
    return {"feedbacks": [], "codigos": {}, "memorias": []}

def _config_github():
    token = st.secrets.get("GITHUB_TOKEN", "").strip()
    repo = st.secrets.get("GITHUB_REPO", "").strip()
    if "https://github.com" in repo:
        repo = repo.split("https://github.com")[-1]
    repo = repo.strip("/")
    return token, repo

def _montar_url(repo):
    s = chr(47)
    return f"https:{s}{s}https://github.com{s}repos{s}{repo}{s}contents{s}{ARQUIVO_NUVEM}"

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
            for chave in ("feedbacks", "codigos", "memorias"):
                if chave not in dados:
                    dados[chave] = [] if chave != "codigos" else {}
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
        st.error(f"Detalhe GitHub ({e.code}) em '{repo}': {detalhe[:160]}", icon=":material/error:")
        return False
    except Exception as e:
        st.error(f"Erro de conexão: {e}", icon=":material/error:")
        return False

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
