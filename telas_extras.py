import json
import uuid
import streamlit as st
import nuvem_db

try:
    from pypdf import PdfReader
    TEM_PDF = True
except ImportError:
    TEM_PDF = False

def verificar_acesso_criador(senha_criador, chave_widget):
    if st.session_state.get("criador_autenticado", False):
        return True
    s_digitada = st.text_input("Código de acesso do criador:", type="password", key=chave_widget)
    if st.button("Desbloquear Painel", icon=":material/lock_open:", key=f"btn_{chave_widget}", type="primary"):
        if s_digitada.strip() == str(senha_criador).strip():
            st.session_state.criador_autenticado = True
            st.rerun()
        else:
            st.error("Código de acesso incorreto.", icon=":material/error:")
    return False

def exibir_tela_pedir_creditos(obter_data_hora_atual):
    st.subheader(":material/support_agent: Pedir Créditos Grátis (Chat Privado com o Criador)")
    st.caption("Conversa 100% privada entre você e o criador Luca Legal. Ninguém mais consegue ver sua conversa ou o código que você receber.")

    if "chat_privado_chave" not in st.session_state:
        st.session_state.chat_privado_chave = None

    if not st.session_state.chat_privado_chave:
        st.info("Para garantir sua privacidade e impedir que outras pessoas peguem seu código, informe seu **nome na vida real**, seu **apelido (opcional)** e crie um **PIN secreto de 4 números** para abrir sua sala privada.", icon=":material/lock:")
        with st.form("form_entrar_chat_privado"):
            nome_real = st.text_input("Seu nome completo na vida real:", placeholder="Ex: João Silva")
            apelido_user = st.text_input("Seu apelido (opcional — caso seja conhecido por ele):", placeholder="Ex: Joãozinho, Jota, etc.")
            pin_user = st.text_input("Crie ou digite seu PIN secreto (4 números):", type="password", max_chars=4, placeholder="Ex: 1234")
            if st.form_submit_button("Entrar na Conversa Privada", icon=":material/chat:", type="primary"):
                if len(nome_real.strip()) >= 3 and pin_user.strip().isdigit() and len(pin_user.strip()) == 4:
                    with st.spinner("Abrindo sua sala privada..."):
                        chave, _ = nuvem_db.abrir_ou_criar_chat_privado(nome_real, pin_user, apelido_user)
                    st.session_state.chat_privado_chave = chave
                    st.rerun()
                else:
                    st.error("Digite seu **nome real** (mínimo 3 letras) e um **PIN de 4 números**.", icon=":material/error:")
    else:
        chave_atual = st.session_state.chat_privado_chave
        col_top1, col_top2, col_top3 = st.columns((0.55, 0.25, 0.20))
        chat_dados = nuvem_db.obter_chat_privado(chave_atual)
        if not chat_dados:
            st.session_state.chat_privado_chave = None
            st.rerun()

        col_top1.success(f"Sala privada de: **{chat_dados['nome_real']}**", icon=":material/verified_user:")
        if col_top2.button("Atualizar Mensagens", icon=":material/refresh:", use_container_width=True):
            st.rerun()
        if col_top3.button("Sair da Sala", icon=":material/logout:", use_container_width=True):
            st.session_state.chat_privado_chave = None
            st.rerun()

        for m in chat_dados.get("mensagens", []):
            eh_criador = (m.get("remetente") == "criador")
            with st.chat_message("assistant" if eh_criador else "user", avatar=":material/verified:" if eh_criador else ":material/person:"):
                rotulo = f"**Luca Legal (Criador)** • *{m.get('data', '')}*" if eh_criador else f"**{chat_dados['nome_real']}** • *{m.get('data', '')}*"
                st.caption(rotulo)
                st.markdown(m.get("texto", ""))

        if msg_pedido := st.chat_input("Escreva sua mensagem privada para o criador...", key="in_pedido_privado"):
            with st.spinner("Enviando mensagem privada..."):
                nuvem_db.enviar_msg_chat_privado(chave_atual, "usuario", msg_pedido.strip(), obter_data_hora_atual())
            st.rerun()

def exibir_tela_atender_pedidos(senha_criador, obter_data_hora_atual):
    st.subheader(":material/forum: Atender Pedidos de Créditos (Acesso Restrito)")
    if not verificar_acesso_criador(senha_criador, "pwd_pedidos"):
        return

    chats = nuvem_db.listar_todos_chats_privados()
    if not chats:
        st.info("Nenhum usuário iniciou conversa privada ainda.", icon=":material/info:")
        return

    opcoes_chaves = list(chats.keys())
    nomes_exibicao = {k: f"{chats[k]['nome_real']} ({len(chats[k]['mensagens'])} msgs)" for k in opcoes_chaves}

    col_sel, col_ref = st.columns((0.8, 0.2))
    chave_escolhida = col_sel.selectbox("Selecione o usuário para conversar:", opcoes_chaves, format_func=lambda x: nomes_exibicao[x])
    if col_ref.button("Atualizar", icon=":material/refresh:", use_container_width=True):
        st.rerun()

    chat_sel = chats[chave_escolhida]
    st.divider()
    st.markdown(f"#### Conversa Privada com **{chat_sel['nome_real']}**")

    for m in chat_sel.get("mensagens", []):
        eh_criador = (m.get("remetente") == "criador")
        with st.chat_message("assistant" if eh_criador else "user", avatar=":material/verified:" if eh_criador else ":material/person:"):
            rotulo = f"**Você (Criador)** • *{m.get('data', '')}*" if eh_criador else f"**{chat_sel['nome_real']}** • *{m.get('data', '')}*"
            st.caption(rotulo)
            st.markdown(m.get("texto", ""))

    with st.expander("Gerar e Enviar Código Único Direto Nesta Conversa", expanded=True, icon=":material/bolt:"):
        cg1, cg2 = st.columns((0.6, 0.4))
        qtd_cred = cg1.selectbox("Quantidade de créditos grátis:", (50, 100, 300, 500, 1000), key="sel_cred_priv")
        if cg2.button("Gerar e Enviar Código Agora", icon=":material/send:", type="primary", use_container_width=True):
            novo_cod = f"LUCA-{qtd_cred}-{str(uuid.uuid4())[:6].upper()}"
            with st.spinner("Gerando código exclusivo e enviando..."):
                ok_cod = nuvem_db.criar_codigo_credito(novo_cod, qtd_cred)
                if ok_cod:
                    texto_entrega = f"Aqui está seu código exclusivo de **{qtd_cred} créditos gratuitos**:\n\n`{novo_cod}`\n\nVá em **Resgatar Créditos** no menu **⋮** e ative agora!"
                    nuvem_db.enviar_msg_chat_privado(chave_escolhida, "criador", texto_entrega, obter_data_hora_atual())
            st.rerun()

    if resp_criador := st.chat_input(f"Responder para {chat_sel['nome_real']}...", key="in_resp_criador"):
        with st.spinner("Enviando resposta..."):
            nuvem_db.enviar_msg_chat_privado(chave_escolhida, "criador", resp_criador.strip(), obter_data_hora_atual())
        st.rerun()

    if st.button("Encerrar e Apagar Esta Conversa", icon=":material/delete:", key="del_chat_priv"):
        nuvem_db.apagar_chat_privado(chave_escolhida)
        st.rerun()

def exibir_tela_creditos(obter_creditos, alterar_creditos, senha_criador):
    st.subheader(":material/bolt: Central de Créditos 100% Gratuitos — L.U.C.AI")
    st.metric("Seu Saldo Atual", f"{obter_creditos()} créditos grátis", help="Todos os créditos da L.U.C.AI são totalmente gratuitos!")
    st.caption("Consumo por uso: Mensagem = **1 crédito** | Pesquisa Web / Arquivo = **2 créditos**")

    st.info("**Precisa de mais créditos?** Abra a aba **Pedir Créditos (Chat Privado)** na barra lateral para falar direto com o criador **Luca Legal** e receber um código exclusivo só seu!", icon=":material/redeem:")

    with st.form("form_resgate_gratis"):
        cod_input = st.text_input("Digite o Código Gratuito que você recebeu do criador:")
        if st.form_submit_button("Resgatar Créditos de Graça", icon=":material/redeem:", type="primary"):
            cod = cod_input.strip().upper()
            if cod:
                with st.spinner("Validando código na nuvem..."):
                    status_cod, valor_cod = nuvem_db.resgatar_codigo_credito(cod)
                if status_cod == "invalido":
                    st.error("Código inválido. Peça um código gratuito válido ao criador Luca Legal.", icon=":material/error:")
                elif status_cod == "usado":
                    st.error("Este código já foi usado anteriormente. Peça um novo código ao criador!", icon=":material/error:")
                else:
                    alterar_creditos(valor_cod)
                    st.success(f"Parabéns! +{valor_cod} créditos gratuitos adicionados!", icon=":material/check_circle:")
                    st.rerun()

    st.divider()
    with st.expander("Painel do Criador — Gerar Códigos Gratuitos (Acesso Restrito)", expanded=st.session_state.get("criador_autenticado", False)):
        if verificar_acesso_criador(senha_criador, "pwd_cred"):
            col_g1, col_g2 = st.columns(2)
            opcoes_pacotes = (50, 100, 300, 500, 1000)
            pacote_gerar = col_g1.selectbox("Quantidade de créditos grátis:", opcoes_pacotes)
            if col_g2.button("Gerar Código Grátis Agora", icon=":material/key:"):
                novo_cod = f"LUCA-{pacote_gerar}-{str(uuid.uuid4())[:6].upper()}"
                with st.spinner("Salvando código online..."):
                    ok = nuvem_db.criar_codigo_credito(novo_cod, pacote_gerar)
                if ok:
                    st.success("Código gratuito gerado e salvo online! Copie e envie para o usuário:", icon=":material/check_circle:")
                    st.code(novo_cod, language="text")
                else:
                    st.error("Erro ao salvar online. Verifique GITHUB_TOKEN e GITHUB_REPO nos Secrets.", icon=":material/error:")

def exibir_tela_configuracoes(ler_memorias_usuario, criar_nova_conversa):
    st.subheader(":material/settings: Central de Configurações — L.U.C.AI v5.3")
    cfg = st.session_state.cfg
    tabs_nomes = ("1. Personalidade", "2. Memória & Arquivos", "3. Ferramentas & Apps", "4. Atalhos Rápidos", "5. Privacidade & Segurança")
