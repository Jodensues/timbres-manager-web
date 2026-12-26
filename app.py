import streamlit as st
import pandas as pd
from supabase import create_client, Client

# Configuration de la page (adaptée PC et Mobile)
st.set_page_config(page_title="Collection Timbres France", page_icon="📯", layout="wide")

# --- 1. SÉCURITÉ : MOT DE PASSE ---
if "authentifie" not in st.session_state:
    st.session_state.authentifie = False

if not st.session_state.authentifie:
    st.title("📯 Gestion de Collection — Timbres de France")
    mdp = st.text_input("Mot de passe d'accès :", type="password")
    if st.button("Se connecter"):
        if mdp == st.secrets["APP_PASSWORD"]:
            st.session_state.authentifie = True
            st.rerun()
        else:
            st.error("Mot de passe incorrect.")
    st.stop()

# --- 2. CONNEXION SUPABASE ---
@st.cache_resource
def init_supabase() -> Client:
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

supabase = init_supabase()

def charger_donnees():
    cat = supabase.table("catalogue_timbres").select("*").order("id").execute().data
    cotes = supabase.table("cotes_annuelles").select("*").order("annee_cote", desc=True).execute().data
    coll = supabase.table("vue_collection_detaillee").select("*").execute().data
    return pd.DataFrame(cat), pd.DataFrame(cotes), pd.DataFrame(coll)

df_cat, df_cotes, df_coll = charger_donnees()

# --- 3. EN-TÊTE & INDICATEURS GLOBAUX ---
st.title("📯 Collection Philatélique — France (Yvert & Tellier)")

if not df_coll.empty:
    total_timbres = int(df_coll["quantite"].sum())
    valeur_totale = float((df_coll["valeur_unitaire_estimee"] * df_coll["quantite"]).sum())
    nb_doubles = int(df_coll["nombre_de_doubles"].sum())
else:
    total_timbres, valeur_totale, nb_doubles = 0, 0.0, 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("📚 Références catalogue", len(df_cat))
col2.metric("✉️ Timbres possédés", total_timbres)
col3.metric("💶 Valeur estimée", f"{valeur_totale:,.2f} €".replace(",", " "))
col4.metric("🔁 Doubles disponibles", nb_doubles)

st.divider()

# --- 4. ONGLETS DE NAVIGATION ---
tab1, tab2, tab3, tab4 = st.tabs([
    "➕ Saisie & Collection",
    "🔁 Mes Doubles",
    "🔍 Mancoliste (Mobile)",
    "📖 Catalogue & Cotes"
])

# ONGLET 1 : SAISIE ET COLLECTION
with tab1:
    st.subheader("Ajouter ou modifier un timbre dans ma collection")
    if df_cat.empty:
        st.warning("Le catalogue est vide pour le moment.")
    else:
        options_timbres = {f"N° {r['numero_yt']} ({r['annee']}) — {r['titre']}": r['id'] for _, r in df_cat.iterrows()}
        with st.form("form_ajout"):
            c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
            choix_label = c1.selectbox("Timbre (Y&T)", list(options_timbres.keys()))
            type_t = c2.selectbox("Type", ["**", "*", "O"])
            etat_t = c3.selectbox("État", ["Très bon", "Bon", "Abîmé"])
            qte_t = c4.number_input("Quantité", min_value=1, value=1, step=1)
            notes_t = st.text_input("Notes personnelles (facultatif)")
            
            if st.form_submit_button("💾 Enregistrer dans ma collection"):
                t_id = options_timbres[choix_label]
                supabase.table("ma_collection").upsert({
                    "timbre_id": t_id,
                    "type_timbre": type_t,
                    "etat": etat_t,
                    "quantite": qte_t,
                    "notes": notes_t
                }, on_conflict="timbre_id,type_timbre,etat").execute()
                st.success("Timbre enregistré !")
                st.rerun()

    st.subheader("Mes timbres en collection")
    if df_coll.empty:
        st.info("Aucun timbre enregistré dans votre collection pour l'instant.")
    else:
        df_aff = df_coll[["numero_yt", "annee", "titre", "type_timbre", "etat", "quantite", "cote_unitaire_brute", "valeur_unitaire_estimee"]].copy()
        df_aff.columns = ["N° Y&T", "Année", "Titre", "Type", "État", "Qté", "Cote brute (€)", "Valeur ajustée (€)"]
        st.dataframe(df_aff, use_container_width=True, hide_index=True)

# ONGLET 2 : MES DOUBLES
with tab2:
    st.subheader("Exemplaires en surplus (Quantité > 1)")
    if not df_coll.empty and (df_coll["nombre_de_doubles"] > 0).any():
        df_dbl = df_coll[df_coll["nombre_de_doubles"] > 0][["numero_yt", "annee", "titre", "type_timbre", "etat", "nombre_de_doubles", "valeur_unitaire_estimee"]].copy()
        df_dbl.columns = ["N° Y&T", "Année", "Titre", "Type", "État", "Nb doubles", "Valeur unitaire (€)"]
        st.dataframe(df_dbl, use_container_width=True, hide_index=True)
    else:
        st.info("Aucun double détecté pour le moment.")

# ONGLET 3 : MANCOLISTE
with tab3:
    st.subheader("Timbres manquants au catalogue")
    recherche = st.text_input("Filtrer par numéro Y&T, année ou mot-clé :")
    possedes_yt = set(df_coll["numero_yt"]) if not df_coll.empty else set()
    df_manco = df_cat[~df_cat["numero_yt"].isin(possedes_yt)][["numero_yt", "annee", "titre"]].copy()
    if recherche:
        mask = df_manco.apply(lambda r: recherche.lower() in str(r["numero_yt"]).lower() or recherche.lower() in str(r["annee"]) or recherche.lower() in str(r["titre"]).lower(), axis=1)
        df_manco = df_manco[mask]
    df_manco.columns = ["N° Y&T", "Année", "Intitulé"]
    st.write(f"**{len(df_manco)} timbre(s) manquant(s)**")
    st.dataframe(df_manco, use_container_width=True, hide_index=True)

# ONGLET 4 : CATALOGUE & COTES
with tab4:
    st.subheader("Référentiel complet et historique des cotes")
    if not df_cat.empty and not df_cotes.empty:
        df_complet = pd.merge(df_cat, df_cotes, left_on="id", right_on="timbre_id", how="left")
        df_complet = df_complet[["numero_yt", "annee", "titre", "annee_cote", "cote_neuf_sc", "cote_neuf_ac", "cote_oblitere"]]
        df_complet.columns = ["N° Y&T", "Année", "Titre", "Année cote", "Cote ** (€)", "Cote * (€)", "Cote O (€)"]
        st.dataframe(df_complet, use_container_width=True, hide_index=True)
