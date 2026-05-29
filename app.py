import streamlit as st
import hashlib
import pandas as pd
import plotly.graph_objects as go
import copy
from supabase import create_client
from datetime import datetime

# -----------------------------------
# CONFIG
# -----------------------------------
st.set_page_config(
    page_title="Carteira de Investimentos",
    layout="wide"
)

# -----------------------------------
# SUPABASE
# -----------------------------------
SUPABASE_URL = "https://bgjkdiuoyzahbioucrdy.supabase.co"
SUPABASE_KEY = "sb_publishable_LlDIdjQfCw5-aP_wGyP9Gg_4_iT7zJu"

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# -----------------------------------
# HASH
# -----------------------------------
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# -----------------------------------
# USER
# -----------------------------------
def create_user(username, password):
    existing = supabase.table("users").select("*").eq("username", username).execute()

    if existing.data:
        return False

    supabase.table("users").insert({
        "username": username,
        "password": hash_password(password)
    }).execute()

    return True


def login(username, password):
    result = supabase.table("users").select("*").eq("username", username).execute()

    if not result.data:
        return False

    user = result.data[0]
    return user["password"] == hash_password(password)

# -----------------------------------
# LOGIN
# -----------------------------------
if "user" not in st.session_state:

    st.title("💰 Carteira de Investimentos")

    username = st.text_input("Usuário")
    password = st.text_input("Senha", type="password")

    col1, col2 = st.columns(2)

    if col1.button("Entrar"):
        if login(username, password):
            st.session_state.user = username
            st.success("Login realizado!")
            st.rerun()
        else:
            st.error("Login inválido")

    if col2.button("Criar conta"):
        if create_user(username, password):
            st.success("Conta criada!")
        else:
            st.error("Usuário já existe")

    st.stop()

# -----------------------------------
# USER LOGADO
# -----------------------------------
user = st.session_state.user

dados = supabase.table("investments").select("*").eq("user", user).execute()
df = pd.DataFrame(dados.data)

if not df.empty:
    for col in ["valor", "entrada", "rent", "meta"]:
        if col in df.columns:
            df[col] = df[col].astype(float)

# -----------------------------------
# TIPOS
# -----------------------------------
TIPOS = [
    "Tesouro Selic", "Tesouro IPCA+", "Tesouro Prefixado",
    "CDB", "LCI", "LCA", "Debêntures", "CRI/CRA",
    "FII", "Ações", "ETF", "BDR",
    "Criptomoedas", "Dólar", "Ouro",
    "Fundos Imobiliários", "Fundos Multimercado",
    "Previdência Privada", "Conta remunerada",
    "Poupança", "Outro"
]

# -----------------------------------
# MENU
# -----------------------------------
st.sidebar.title("📊 Menu")

menu = st.sidebar.radio(
    "Navegação",
    [
        "🏠 Início",
        "➕ Adicionar investimento",
        "✏️ Editar investimento",
        "📂 Carteira",
        "🗑️ Remover investimentos"
    ]
)

# -----------------------------------
# HOME
# -----------------------------------
if menu == "🏠 Início":

    st.title("📊 Sua Carteira")
    st.write(f"Bem-vindo, {user} 👋")

    if not df.empty:

        sim = copy.deepcopy(df)

        meses = 120
        serie = []

        for _ in range(meses):
            total = 0

            for i in range(len(sim)):
                sim.at[i, "valor"] = float(sim.at[i, "valor"]) * (1 + float(sim.at[i, "rent"]))
                sim.at[i, "valor"] += float(sim.at[i, "entrada"])
                total += sim.at[i, "valor"]

            serie.append(total)

        fig = go.Figure()
        fig.add_trace(go.Scatter(y=serie, mode="lines"))
        fig.update_layout(template="plotly_dark", height=400)

        st.plotly_chart(fig, use_container_width=True)

# -----------------------------------
# ADICIONAR INVESTIMENTO
# -----------------------------------
elif menu == "➕ Adicionar investimento":

    st.title("➕ Novo investimento")

    col1, col2 = st.columns(2)

    nome = col1.text_input("Nome")
    categoria = col2.selectbox("Tipo", TIPOS)

    valor = st.number_input(
        "Valor de entrada (R$)",
        min_value=0.0,
        step=10.0,
        format="%.2f"
    )

    meta = st.number_input(
        "Meta (R$)",
        min_value=0.0,
        step=10.0,
        format="%.2f"
    )

    venc = st.date_input(
        "Data alvo",
        min_value=datetime(2000, 1, 1),
        max_value=datetime(2099, 12, 31)
    )

    tipo_rent = st.selectbox("Tipo de rentabilidade", ["Mensal", "Anual"])

    rent = st.number_input(
        "Rentabilidade (%)",
        min_value=0.0,
        value=10.0,
        step=0.1,
        format="%.2f"
    )

    if tipo_rent == "Anual":
        rent_m = (rent / 100) / 12
    else:
        rent_m = rent / 100

    hoje = datetime.today()
    meses = max(1, (venc - hoje.date()).days // 30)

    recomendado = 0.0

    if meta > 0:
        try:
            if rent_m == 0:
                recomendado = (meta - valor) / meses
            else:
                fator = (1 + rent_m) ** meses
                recomendado = ((meta - valor * fator) * rent_m) / (fator - 1)

            recomendado = max(recomendado, 0)

        except:
            recomendado = 0

        st.info(f"💡 Aporte sugerido: R$ {recomendado:,.2f}")

    modo = st.radio("Como deseja definir o aporte?", ["Usar sugerido", "Manual"])

    if modo == "Usar sugerido":
        entrada = recomendado
    else:
        entrada = st.number_input("Aporte mensal (R$)", 0.0)

    if st.button("Salvar investimento"):

        supabase.table("investments").insert({
            "user": user,
            "nome": nome,
            "categoria": categoria,
            "valor": float(valor),
            "entrada": float(entrada),
            "rent": float(rent_m),
            "meta": float(meta),
            "vencimento": str(venc)
        }).execute()

        st.success("Investimento salvo!")
        st.rerun()

# -----------------------------------
# CARTEIRA
# -----------------------------------
elif menu == "📂 Carteira":

    st.title("📂 Seus investimentos")

    if df.empty:

        st.info("Nenhum investimento cadastrado.")

    else:

        # -----------------------------------
        # RESUMO
        # -----------------------------------

        total = df["valor"].sum()
        aporte_total = df["entrada"].sum()
        quantidade = len(df)

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "💰 Patrimônio Total",
            f"R$ {total:,.2f}"
        )

        col2.metric(
            "📈 Aporte Mensal",
            f"R$ {aporte_total:,.2f}"
        )

        col3.metric(
            "📂 Quantidade",
            quantidade
        )

        st.divider()

        # -----------------------------------
        # TABELA
        # -----------------------------------

        st.subheader("📋 Lista de investimentos")

        df_exibir = df.copy()

        df_exibir["valor"] = df_exibir["valor"].apply(
            lambda x: f"R$ {x:,.2f}"
        )

        df_exibir["entrada"] = df_exibir["entrada"].apply(
            lambda x: f"R$ {x:,.2f}"
        )

        df_exibir["meta"] = df_exibir["meta"].apply(
            lambda x: f"R$ {x:,.2f}"
        )

        df_exibir["rent"] = df_exibir["rent"].apply(
            lambda x: f"{x * 100:.2f}%"
        )

        df_exibir = df_exibir.rename(columns={

            "nome": "Investimento",
            "categoria": "Categoria",
            "valor": "Valor Inicial",
            "entrada": "Aporte Mensal",
            "rent": "Rentabilidade",
            "meta": "Meta",
            "vencimento": "Data Alvo"

        })

        st.dataframe(
            df_exibir,
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        # -----------------------------------
        # GRÁFICO PIZZA
        # -----------------------------------

        st.subheader("🥧 Distribuição da carteira")

        pizza = df.groupby("categoria")["valor"].sum().reset_index()

        fig_pizza = go.Figure(
            data=[
                go.Pie(
                    labels=pizza["categoria"],
                    values=pizza["valor"],
                    hole=0.4
                )
            ]
        )

        fig_pizza.update_layout(
            template="plotly_dark",
            height=500
        )

        st.plotly_chart(
            fig_pizza,
            use_container_width=True
        )

        st.divider()

        # -----------------------------------
        # GRÁFICO TOTAL
        # -----------------------------------

        st.subheader("📊 Evolução TOTAL da carteira")

        sim_total = copy.deepcopy(df)

        serie_total = []

        for _ in range(120):

            total_simulado = 0

            for i in range(len(sim_total)):

                sim_total.at[i, "valor"] = (
                    float(sim_total.at[i, "valor"])
                    * (1 + float(sim_total.at[i, "rent"]))
                )

                sim_total.at[i, "valor"] += float(
                    sim_total.at[i, "entrada"]
                )

                total_simulado += sim_total.at[i, "valor"]

            serie_total.append(total_simulado)

        fig_total = go.Figure()

        fig_total.add_trace(
            go.Scatter(
                y=serie_total,
                mode="lines",
                name="Carteira Total"
            )
        )

        fig_total.update_layout(
            template="plotly_dark",
            height=450,
            xaxis_title="Meses",
            yaxis_title="Valor (R$)"
        )

        st.plotly_chart(
            fig_total,
            use_container_width=True
        )

        st.divider()

        # -----------------------------------
        # GRÁFICO INDIVIDUAL
        # -----------------------------------

        st.subheader("📈 Evolução individual")

        fig_individual = go.Figure()

        for idx, row in df.iterrows():

            valor = float(row["valor"])
            entrada = float(row["entrada"])
            rent = float(row["rent"])

            sim = valor

            serie = []

            for _ in range(120):

                sim = sim * (1 + rent)
                sim += entrada

                serie.append(sim)

            fig_individual.add_trace(
                go.Scatter(
                    y=serie,
                    mode="lines",
                    name=row["nome"]
                )
            )

        fig_individual.update_layout(
            template="plotly_dark",
            height=550,
            xaxis_title="Meses",
            yaxis_title="Valor (R$)"
        )

        st.plotly_chart(
            fig_individual,
            use_container_width=True
        )

        st.divider()

        # -----------------------------------
        # ANÁLISE INDIVIDUAL
        # -----------------------------------

        st.subheader("🔍 Analisar investimento específico")

        investimento = st.selectbox(
            "Selecione o investimento",
            df["nome"].tolist()
        )

        inv = df[df["nome"] == investimento].iloc[0]

        valor = float(inv["valor"])
        entrada = float(inv["entrada"])
        rent = float(inv["rent"])

        sim = valor

        serie = []

        for _ in range(120):

            sim = sim * (1 + rent)
            sim += entrada

            serie.append(sim)

        fig = go.Figure()

        fig.add_trace(
            go.Scatter(
                y=serie,
                mode="lines",
                name=investimento
            )
        )

        fig.update_layout(
            template="plotly_dark",
            height=450,
            xaxis_title="Meses",
            yaxis_title="Valor (R$)"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

# -----------------------------------
# REMOVER
# -----------------------------------
elif menu == "🗑️ Remover investimentos":

    st.title("🗑️ Remover")

    if df.empty:
        st.info("Nada para remover.")

    else:
        selecionados = st.multiselect("Selecione", df["nome"].tolist())

        if st.button("Excluir"):
            for nome in selecionados:
                supabase.table("investments").delete().eq("nome", nome).eq("user", user).execute()

            st.success("Removido!")
            st.rerun()