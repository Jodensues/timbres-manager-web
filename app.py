
import streamlit as st
import pandas as pd
from supabase import create_client, Client

st.set_page_config(page_title="Collection Timbres France", page_icon="📯", layout="wide")

# --- 1. SÉCURITÉ : MOT DE PASSE (VALIDABLE PAR ENTRÉE) ---
if "authentifie" not in st.session_state:
    st.session_state.authentifie = False

if not st.session_state.authentifie:
    st.title("📯 Gestion de Collection — Timbres de France")
    with st.form("form_connexion"):
        mdp = st.text_input("Mot de passe d'accès :", type="password", autocomplete="current-password")
        if st.form_submit_button("Se connecter"):
            if mdp == st.secrets["APP_PASSWORD"]:
                st.session_state.authentifie = True
                st.rerun()
            else:
                st.error("Mot de passe incorrect.")
    st.stop()

# --- 2. CONNEXION SUPABASE & CHARGEMENT PAGINÉ (> 1000 LIGNES) ---
@st.cache_resource
def init_supabase() -> Client:
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

supabase = init_supabase()

def fetch_all(table_name: str, order_col: str = "id", desc: bool = False):
    all_rows = []
    start = 0
    step = 1000
    while True:
        res = (
            supabase.table(table_name)
            .select("*")
            .order(order_col, desc=desc)
            .range(start, start + step - 1)
            .execute()
        )
        data = res.data or []
        all_rows.extend(data)
        if len(data) < step:
            break
        start += step
    return all_rows

@st.cache_data(ttl=30)
def charger_donnees():
    cat = fetch_all("catalogue_timbres", order_col="id", desc=False)
    cotes = fetch_all("cotes_annuelles", order_col="annee_cote", desc=False)
    cotes_an = fetch_all("cotes_annees_completes", order_col="annee_cote", desc=False)
    coll = fetch_all("vue_collection_detaillee", order_col="id", desc=True)
    albums = fetch_all("albums", order_col="nom", desc=False)
    blocs = fetch_all("catalogue_blocs", order_col="id", desc=False)
    cotes_blocs = fetch_all("cotes_blocs", order_col="annee_cote", desc=False)
    return (
        pd.DataFrame(cat),
        pd.DataFrame(cotes),
        pd.DataFrame(cotes_an),
        pd.DataFrame(coll),
        pd.DataFrame(albums),
        pd.DataFrame(blocs),
        pd.DataFrame(cotes_blocs),
    )

def rafraichir_donnees():
    charger_donnees.clear()
    st.rerun()

df_cat, df_cotes, df_cotes_an, df_coll, df_albums, df_blocs, df_cotes_blocs = charger_donnees()

# --- 3. EN-TÊTE & INDICATEURS GLOBAUX ---
st.title("📯 Collection Philatélique — France (Yvert & Tellier)")

if not df_coll.empty:
    df_gardes = df_coll[df_coll["a_echanger"] == False]
    df_echange = df_coll[df_coll["a_echanger"] == True]
    total_timbres = int(df_gardes["quantite"].sum()) if not df_gardes.empty else 0
    valeur_totale = float((df_gardes["valeur_unitaire_estimee"] * df_gardes["quantite"]).sum()) if not df_gardes.empty else 0.0
    nb_echange = int(df_echange["quantite"].sum()) if not df_echange.empty else 0
else:
    df_gardes = pd.DataFrame()
    df_echange = pd.DataFrame()
    total_timbres, valeur_totale, nb_echange = 0, 0.0, 0

total_blocs, valeur_blocs = 0, 0.0
if not df_blocs.empty:
    df_blocs_possedes = df_blocs[df_blocs["quantite"] > 0]
    total_blocs = int(df_blocs_possedes["quantite"].sum()) if not df_blocs_possedes.empty else 0
    if not df_cotes_blocs.empty and not df_blocs_possedes.empty:
        dern_cb = df_cotes_blocs.sort_values("annee_cote").groupby("bloc_id").last().reset_index()
        m_b = pd.merge(df_blocs_possedes, dern_cb[["bloc_id", "cote"]], left_on="id", right_on="bloc_id", how="left")
        m_b["cote"] = m_b["cote"].fillna(0.0)
        valeur_blocs = float((m_b["quantite"] * m_b["cote"]).sum())

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("📚 Références catalogue", len(df_cat))
col2.metric("✉️ Timbres en collection", total_timbres)
col3.metric("📑 Carnets / Blocs / Feuilles", total_blocs)
col4.metric("💶 Valeur globale", f"{(valeur_totale + valeur_blocs):,.2f} €".replace(",", " "))
col5.metric("🔄 À échanger / vendre", nb_echange)

st.divider()

# --- 4. ONGLETS ---
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "➕ Collection & Saisie",
    "📑 Carnets, Blocs & Feuilles",
    "🔄 À échanger / vendre",
    "📒 Albums (Visuel)",
    "🛒 Opportunités d'achat",
    "📖 Catalogue, Cotes & Graphiques"
])

# ONGLET 1 : COLLECTION & SAISIE UNITAIRE
with tab1:
    st.subheader("Ajouter un timbre physique")
    if df_cat.empty:
        st.warning("Le catalogue est vide.")
    else:
        pf1, pf2 = st.columns([1.5, 1.5])
        periodes = [
            "Toutes les périodes",
            "1849–1900 (Classiques)",
            "1901–1940 (Semi-modernes)",
            "1941–1970 (Modernes)",
            "1971–2000",
            "2001 et après"
        ]
        choix_periode = pf1.selectbox("Filtrer par période", periodes)
        filtre_rapide = pf2.text_input("Recherche rapide (ex: 105, 17A, Cérès...)")

        df_filtre = df_cat.copy()
        if choix_periode == "1849–1900 (Classiques)":
            df_filtre = df_filtre[(df_filtre["annee"] >= 1849) & (df_filtre["annee"] <= 1900)]
        elif choix_periode == "1901–1940 (Semi-modernes)":
            df_filtre = df_filtre[(df_filtre["annee"] >= 1901) & (df_filtre["annee"] <= 1940)]
        elif choix_periode == "1941–1970 (Modernes)":
            df_filtre = df_filtre[(df_filtre["annee"] >= 1941) & (df_filtre["annee"] <= 1970)]
        elif choix_periode == "1971–2000":
            df_filtre = df_filtre[(df_filtre["annee"] >= 1971) & (df_filtre["annee"] <= 2000)]
        elif choix_periode == "2001 et après":
            df_filtre = df_filtre[df_filtre["annee"] >= 2001]

        if filtre_rapide.strip():
            mot = filtre_rapide.strip().lower()
            df_filtre = df_filtre[
                df_filtre["numero_yt"].astype(str).str.lower().str.contains(mot) |
                df_filtre["titre"].astype(str).str.lower().str.contains(mot)
            ]

        if df_filtre.empty:
            st.info("Aucun timbre ne correspond à ce filtre.")
        else:
            options_timbres = {f"N° {r['numero_yt']} ({r['annee']}) — {r['titre']}": int(r['id']) for _, r in df_filtre.iterrows()}
            choix_label = st.selectbox("Timbre (Y&T)", list(options_timbres.keys()))
            t_id_sel = options_timbres[choix_label]

            if not df_cotes.empty and (df_cotes["timbre_id"] == t_id_sel).any():
                derniere_cote = df_cotes[df_cotes["timbre_id"] == t_id_sel].sort_values("annee_cote").iloc[-1]
                st.info(
                    f"💶 **Cotes catalogue ({int(derniere_cote['annee_cote'])}) :** "
                    f"Neuf ** : **{derniere_cote['cote_neuf_sc']} €** | "
                    f"Neuf * : **{derniere_cote['cote_neuf_ac']} €** | "
                    f"Oblitéré O : **{derniere_cote['cote_oblitere']} €**"
                )
            else:
                st.caption("Aucune cote enregistrée pour ce timbre.")

            options_albums = {"— Non classé —": None}
            if not df_albums.empty:
                for _, a in df_albums.iterrows():
                    options_albums[a["nom"]] = int(a["id"])

            with st.form("form_ajout_v2"):
                c2, c3, c4 = st.columns([1, 1, 1])
                type_t = c2.selectbox("Type", ["**", "*", "O"])
                etat_t = c3.selectbox("État", ["Très bon", "Bon", "Abîmé"])
                qte_t = c4.number_input("Quantité", min_value=1, value=1, step=1)

                c5, c6, c7 = st.columns([1.2, 1.5, 2.3])
                est_var = c5.checkbox("Variété (cote manuelle)")
                cote_man = c6.number_input("Cote manuelle brute (€)", min_value=0.0, value=0.0, step=1.0)
                a_ech = c7.checkbox("Marquer comme À échanger / vendre")

                notes_t = st.text_input("Commentaire personnalisé (oblitération, nuance, défaut...)")

                st.caption("Emplacement physique dans un album (optionnel)")
                a1, a2, a3, a4 = st.columns([2, 1, 1, 1])
                album_label = a1.selectbox("Album", list(options_albums.keys()))
                page_t = a2.number_input("Page", min_value=0, value=0, step=1)
                ligne_t = a3.number_input("Ligne", min_value=0, value=0, step=1)
                col_t = a4.number_input("Case", min_value=0, value=0, step=1)

                if st.form_submit_button("💾 Enregistrer"):
                    payload = {
                        "timbre_id": t_id_sel,
                        "type_timbre": type_t,
                        "etat": etat_t,
                        "quantite": int(qte_t),
                        "notes": notes_t.strip() or None,
                        "a_echanger": bool(a_ech),
                        "est_variete": bool(est_var),
                        "cote_manuelle": float(cote_man) if est_var else None,
                        "album_id": options_albums[album_label],
                        "page": int(page_t) if page_t > 0 else None,
                        "ligne": int(ligne_t) if ligne_t > 0 else None,
                        "colonne": int(col_t) if col_t > 0 else None,
                    }
                    supabase.table("ma_collection").insert(payload).execute()
                    st.success("Timbre ajouté !")
                    rafraichir_donnees()
    st.divider()
    st.subheader("Mes timbres en collection")
    if df_gardes.empty:
        st.info("Aucun timbre enregistré en collection.")
    else:
        fc1, fc2 = st.columns([1.5, 2])
        filtre_rangement = fc1.selectbox(
            "Filtrer par rangement",
            ["Tous les timbres", "Non rangés (sans album)", "Déjà rangés en album"]
        )
        recherche_coll = fc2.text_input("Chercher dans ma collection (N° Y&T, année ou titre)")

        df_gardes_filtre = df_gardes.copy()
        if filtre_rangement == "Non rangés (sans album)":
            df_gardes_filtre = df_gardes_filtre[df_gardes_filtre["album_id"].isna()]
        elif filtre_rangement == "Déjà rangés en album":
            df_gardes_filtre = df_gardes_filtre[df_gardes_filtre["album_id"].notna()]

        if recherche_coll.strip():
            m_coll = recherche_coll.strip().lower()
            df_gardes_filtre = df_gardes_filtre[
                df_gardes_filtre["numero_yt"].astype(str).str.lower().str.contains(m_coll) |
                df_gardes_filtre["annee"].astype(str).str.contains(m_coll) |
                df_gardes_filtre["titre"].astype(str).str.lower().str.contains(m_coll)
            ]

        df_gardes_filtre = df_gardes_filtre.sort_values(by=["timbre_id", "id"], ascending=[True, True]).reset_index(drop=True)

        st.caption(f"Affichage de **{len(df_gardes_filtre)}** timbre(s) sur {len(df_gardes)} — **Cliquez sur une ligne pour la ranger ou la modifier**")

        df_aff = df_gardes_filtre[[
            "id", "numero_yt", "annee", "titre", "type_timbre", "etat", "quantite",
            "est_variete", "cote_unitaire_brute", "valeur_unitaire_estimee",
            "nom_album", "page", "ligne", "colonne", "notes"
        ]].copy()
        df_aff.columns = [
            "ID", "N° Y&T", "Année", "Titre", "Type", "État", "Qté",
            "Variété", "Cote brute (€)", "Valeur (€)", "Album", "Page", "Ligne", "Case", "Commentaire"
        ]
        selection = st.dataframe(
            df_aff,
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key="table_coll_click"
        )

        if not df_gardes_filtre.empty:
            st.divider()
            lignes_sel = selection.selection.rows if selection and hasattr(selection, "selection") else []
            if lignes_sel:
                ligne_edit = df_gardes_filtre.iloc[lignes_sel[0]]
                id_choisi = int(ligne_edit["id"])
                st.subheader(f"✏️ Fiche sélectionnée : N° {ligne_edit['numero_yt']} ({ligne_edit['annee']}) — {ligne_edit['titre']}")
            else:
                st.subheader("✏️ Ranger ou modifier un timbre")
                st.caption("💡 Astuce : cliquez directement sur une ligne dans le tableau ci-dessus, ou choisissez ci-dessous :")
                options_edit = {
                    f"N° {r['numero_yt']} ({r['annee']}) [{r['type_timbre']}] — ID #{int(r['id'])}": int(r["id"])
                    for _, r in df_gardes_filtre.iterrows()
                }
                label_edit = st.selectbox("Choisir le timbre à modifier", list(options_edit.keys()), key="edit_id_sel")
                id_choisi = options_edit[label_edit]
                ligne_edit = df_gardes[df_gardes["id"] == id_choisi].iloc[0]

            options_albums_edit = {"— Non classé —": None}
            if not df_albums.empty:
                for _, a in df_albums.iterrows():
                    options_albums_edit[a["nom"]] = int(a["id"])
            noms_albums_list = list(options_albums_edit.keys())
            album_actuel = ligne_edit["nom_album"] if pd.notna(ligne_edit["nom_album"]) and ligne_edit["nom_album"] in noms_albums_list else "— Non classé —"

            types_list = ["**", "*", "O"]
            etats_list = ["Très bon", "Bon", "Abîmé"]

            with st.form("form_edition_timbre"):
                e1, e2, e3 = st.columns(3)
                new_type = e1.selectbox("Type", types_list, index=types_list.index(ligne_edit["type_timbre"]))
                new_etat = e2.selectbox("État", etats_list, index=etats_list.index(ligne_edit["etat"]))
                new_qte = e3.number_input("Quantité", min_value=1, value=int(ligne_edit["quantite"]), step=1)

                e4, e5, e6 = st.columns([1.2, 1.5, 2.3])
                new_var = e4.checkbox("Variété", value=bool(ligne_edit["est_variete"]))
                val_cote_man = float(ligne_edit["cote_manuelle"]) if pd.notna(ligne_edit["cote_manuelle"]) else 0.0
                new_cote_man = e5.number_input("Cote manuelle (€)", min_value=0.0, value=val_cote_man, step=1.0)
                new_ech = e6.checkbox("À échanger / vendre", value=bool(ligne_edit["a_echanger"]))

                val_notes = str(ligne_edit["notes"]) if pd.notna(ligne_edit["notes"]) else ""
                new_notes = st.text_input("Commentaire personnalisé", value=val_notes)

                ea1, ea2, ea3, ea4 = st.columns([2, 1, 1, 1])
                new_alb = ea1.selectbox("Album", noms_albums_list, index=noms_albums_list.index(album_actuel))
                new_page = ea2.number_input("Page", min_value=0, value=int(ligne_edit["page"]) if pd.notna(ligne_edit["page"]) else 0, step=1)
                new_ligne = ea3.number_input("Ligne", min_value=0, value=int(ligne_edit["ligne"]) if pd.notna(ligne_edit["ligne"]) else 0, step=1)
                new_col = ea4.number_input("Case", min_value=0, value=int(ligne_edit["colonne"]) if pd.notna(ligne_edit["colonne"]) else 0, step=1)

                b_save, b_del = st.columns([2, 1])
                if b_save.form_submit_button("💾 Enregistrer les modifications"):
                    supabase.table("ma_collection").update({
                        "type_timbre": new_type,
                        "etat": new_etat,
                        "quantite": int(new_qte),
                        "est_variete": bool(new_var),
                        "cote_manuelle": float(new_cote_man) if new_var else None,
                        "a_echanger": bool(new_ech),
                        "notes": new_notes.strip() or None,
                        "album_id": options_albums_edit[new_alb],
                        "page": int(new_page) if new_page > 0 else None,
                        "ligne": int(new_ligne) if new_ligne > 0 else None,
                        "colonne": int(new_col) if new_col > 0 else None,
                    }).eq("id", int(id_choisi)).execute()
                    st.success("Modifications enregistrées !")
                    rafraichir_donnees()

                if b_del.form_submit_button("🗑️ Supprimer définitivement"):
                    supabase.table("ma_collection").delete().eq("id", int(id_choisi)).execute()
                    st.success("Ligne supprimée.")
                    rafraichir_donnees()

# ONGLET 2 : CARNETS, BLOCS, FEUILLETS & FEUILLES
with tab2:
    st.subheader("Gestion des Carnets, Blocs, Feuillets & Feuilles")
    if df_blocs.empty:
        st.info("Aucune référence enregistrée dans cette catégorie.")
    else:
        dern_cotes_b = {}
        if not df_cotes_blocs.empty:
            for _, rc in df_cotes_blocs.sort_values("annee_cote").iterrows():
                dern_cotes_b[int(rc["bloc_id"])] = (int(rc["annee_cote"]), float(rc["cote"]))

        df_b_vue = df_blocs.copy()
        df_b_vue["cote_actuelle"] = df_b_vue["id"].apply(lambda x: dern_cotes_b.get(int(x), (2026, 0.0))[1])
        df_b_vue["total_estime"] = df_b_vue["quantite"] * df_b_vue["cote_actuelle"]

        cb1, cb2, cb3 = st.columns([1.8, 1.4, 1.5])
        cats_dispos = ["Toutes les catégories"] + sorted(df_b_vue["categorie"].unique().tolist())
        cat_sel = cb1.selectbox("Catégorie", cats_dispos)
        statut_b = cb2.selectbox("Afficher", ["Possédés uniquement (Qté > 0)", "Tout le catalogue (y compris manquants)", "Manquants uniquement (Qté = 0)"])
        rech_b = cb3.text_input("Chercher (N° Y&T, année, porte-vue...)")

        if cat_sel != "Toutes les catégories":
            df_b_vue = df_b_vue[df_b_vue["categorie"] == cat_sel]
        if statut_b == "Possédés uniquement (Qté > 0)":
            df_b_vue = df_b_vue[df_b_vue["quantite"] > 0]
        elif statut_b == "Manquants uniquement (Qté = 0)":
            df_b_vue = df_b_vue[df_b_vue["quantite"] == 0]

        if rech_b.strip():
            mb = rech_b.strip().lower()
            df_b_vue = df_b_vue[
                df_b_vue["numero_yt"].astype(str).str.lower().str.contains(mb) |
                df_b_vue["annee"].fillna(0).astype(int).astype(str).str.contains(mb) |
                df_b_vue["porte_vue"].fillna("").astype(str).str.lower().str.contains(mb)
            ]

        df_b_vue = df_b_vue.sort_values(by=["categorie", "id"], ascending=[True, True]).reset_index(drop=True)

        m_b1, m_b2, m_b3 = st.columns(3)
        m_b1.metric("Références affichées", len(df_b_vue))
        m_b2.metric("Exemplaires possédés", int(df_b_vue["quantite"].sum()))
        m_b3.metric("Valeur du filtre", f"{float(df_b_vue['total_estime'].sum()):,.2f} €".replace(",", " "))

        st.caption("💡 **Cliquez sur la case tout à gauche d'une ligne** pour compléter l'année, modifier la quantité, le porte-vue ou suivre sa cote historique :")

        df_b_aff = df_b_vue[[
            "id", "categorie", "numero_yt", "annee", "quantite",
            "cote_actuelle", "total_estime", "porte_vue", "page", "notes"
        ]].copy()
        df_b_aff["annee"] = df_b_aff["annee"].apply(lambda x: int(x) if pd.notna(x) else None)
        df_b_aff["page"] = df_b_aff["page"].apply(lambda x: int(x) if pd.notna(x) else None)
        df_b_aff.columns = [
            "ID", "Catégorie", "N° Y&T", "Année", "Qté",
            "Cote unit. (€)", "Total (€)", "Porte-vue", "Page", "Remarque"
        ]
        sel_bloc = st.dataframe(
            df_b_aff,
            use_container_width=True,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key="table_blocs_click"
        )
        if not df_b_vue.empty:
            st.divider()
            lignes_b_sel = sel_bloc.selection.rows if sel_bloc and hasattr(sel_bloc, "selection") else []
            if lignes_b_sel:
                bloc_edit = df_b_vue.iloc[lignes_b_sel[0]]
                id_bloc_sel = int(bloc_edit["id"])
                st.subheader(f"✏️ Fiche sélectionnée : {bloc_edit['categorie']} — N° {bloc_edit['numero_yt']}")
            else:
                st.subheader("✏️ Compléter ou modifier une référence")
                opts_b = {
                    f"{r['categorie']} — N° {r['numero_yt']} (Qté: {int(r['quantite'])})": int(r["id"])
                    for _, r in df_b_vue.iterrows()
                }
                lbl_b = st.selectbox("Choisir une référence dans la liste filtrée", list(opts_b.keys()), key="sel_bloc_edit")
                id_bloc_sel = opts_b[lbl_b]
                bloc_edit = df_blocs[df_blocs["id"] == id_bloc_sel].iloc[0]

            col_b_form, col_b_hist = st.columns([1.3, 1.2], gap="large")

            with col_b_form:
                st.markdown("**Informations & Rangement (Porte-vue)**")
                with st.form("form_edit_bloc"):
                    fb1, fb2 = st.columns(2)
                    val_an_b = int(bloc_edit["annee"]) if pd.notna(bloc_edit["annee"]) else 0
                    new_an_b = fb1.number_input("Année d'émission (0 si inconnue)", min_value=0, max_value=2035, value=val_an_b, step=1)
                    new_qte_b = fb2.number_input("Quantité possédée", min_value=0, value=int(bloc_edit["quantite"]), step=1)

                    fb3, fb4 = st.columns(2)
                    val_pv = str(bloc_edit["porte_vue"]) if pd.notna(bloc_edit["porte_vue"]) else ""
                    new_pv = fb3.text_input("Porte-vue (ex: 1, 2...)", value=val_pv)
                    val_pg_b = int(bloc_edit["page"]) if pd.notna(bloc_edit["page"]) else 0
                    new_pg_b = fb4.number_input("Page du porte-vue", min_value=0, value=val_pg_b, step=1)

                    val_notes_b = str(bloc_edit["notes"]) if pd.notna(bloc_edit["notes"]) else ""
                    new_notes_b = st.text_input("Commentaire personnalisé", value=val_notes_b)

                    if st.form_submit_button("💾 Enregistrer la fiche"):
                        supabase.table("catalogue_blocs").update({
                            "annee": int(new_an_b) if new_an_b > 0 else None,
                            "quantite": int(new_qte_b),
                            "porte_vue": new_pv.strip() or None,
                            "page": int(new_pg_b) if new_pg_b > 0 else None,
                            "notes": new_notes_b.strip() or None,
                        }).eq("id", id_bloc_sel).execute()
                        st.success("Fiche mise à jour !")
                        rafraichir_donnees()

            with col_b_hist:
                st.markdown("**Cotes & Évolution historique**")
                sub_cb = df_cotes_blocs[df_cotes_blocs["bloc_id"] == id_bloc_sel].sort_values("annee_cote") if not df_cotes_blocs.empty else pd.DataFrame()
                cote_def = float(sub_cb.iloc[-1]["cote"]) if not sub_cb.empty else 0.0

                with st.form("form_cote_bloc"):
                    fcb1, fcb2 = st.columns(2)
                    an_cb = fcb1.number_input("Année de cote", min_value=1900, max_value=2035, value=2026, step=1)
                    val_cb = fcb2.number_input("Cote unitaire (€)", min_value=0.0, value=cote_def, step=1.0)
                    if st.form_submit_button("💾 Enregistrer la cote"):
                        supabase.table("cotes_blocs").upsert({
                            "bloc_id": id_bloc_sel,
                            "annee_cote": int(an_cb),
                            "cote": float(val_cb),
                        }, on_conflict="bloc_id,annee_cote").execute()
                        st.success("Cote enregistrée !")
                        rafraichir_donnees()

                if not sub_cb.empty:
                    st.line_chart(sub_cb.set_index("annee_cote")[["cote"]].rename(columns={"cote": "Cote (€)"}))
                    df_tab_cb = sub_cb[["annee_cote", "cote"]].copy()
                    df_tab_cb["Écart (€)"] = df_tab_cb["cote"].diff().fillna(0.0)
                    df_tab_cb.columns = ["Année cote", "Cote (€)", "Écart (€)"]
                    st.dataframe(df_tab_cb, use_container_width=True, hide_index=True)


# ONGLET 2 : À ÉCHANGER / VENDRE
with tab3:
    st.subheader("Timbres disponibles pour échange ou vente")
    if df_echange.empty:
        st.info("Aucun timbre marqué comme 'À échanger / vendre'.")
    else:
        df_ech_aff = df_echange[[
            "id", "numero_yt", "annee", "titre", "type_timbre", "etat", "quantite",
            "est_variete", "valeur_unitaire_estimee", "nom_album", "notes"
        ]].copy()
        df_ech_aff.columns = [
            "ID", "N° Y&T", "Année", "Titre", "Type", "État", "Qté",
            "Variété", "Valeur (€)", "Album", "Commentaire"
        ]
        st.dataframe(df_ech_aff, use_container_width=True, hide_index=True)

        c_ech1, c_ech2, c_ech3 = st.columns([2, 1.5, 1])
        id_ech = c_ech1.selectbox("ID de la ligne", df_echange["id"].tolist(), key="sel_ech")
        if c_ech2.button("↩️ Remettre en collection"):
            supabase.table("ma_collection").update({"a_echanger": False}).eq("id", int(id_ech)).execute()
            rafraichir_donnees()
        if c_ech3.button("🗑️ Supprimer", key="del_ech"):
            supabase.table("ma_collection").delete().eq("id", int(id_ech)).execute()
            rafraichir_donnees()

# ONGLET 3 : ALBUMS (PLAN VISUEL)
with tab4:
    st.subheader("Créer un album physique")
    with st.form("form_album"):
        c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
        nom_alb = c1.text_input("Nom de l'album (ex. Album 1 : Timbres-poste France)")
        nb_p = c2.number_input("Nb pages", min_value=1, value=64)
        nb_l = c3.number_input("Lignes / page", min_value=1, value=10)
        nb_c = c4.number_input("Cases / ligne", min_value=1, value=6)
        if st.form_submit_button("➕ Créer l'album") and nom_alb.strip():
            supabase.table("albums").insert({
                "nom": nom_alb.strip(),
                "nb_pages": int(nb_p),
                "nb_lignes": int(nb_l),
                "nb_colonnes": int(nb_c)
            }).execute()
            st.success("Album créé !")
            rafraichir_donnees()

    if not df_albums.empty:
        st.subheader("Visualisation « Livre ouvert » de l'album")
        album_map = {r["nom"]: r for _, r in df_albums.iterrows()}
        v1, v2, v3 = st.columns([2, 1, 1])
        nom_sel = v1.selectbox("Choisir un album", list(album_map.keys()))
        alb = album_map[nom_sel]
        max_p = int(alb["nb_pages"])
        page_sel = v2.number_input("Aller à la page", min_value=1, max_value=max_p, value=1)

        with v3.popover("🗑️ Supprimer l'album", use_container_width=True):
            st.warning(f"Supprimer **{nom_sel}** ?\n\nLes timbres rangés dedans ne seront pas supprimés, ils redeviendront **non classés**.")
            if st.button("✅ Confirmer la suppression", key=f"del_alb_{alb['id']}", type="primary", use_container_width=True):
                supabase.table("ma_collection").update({
                    "album_id": None, "page": None, "ligne": None, "colonne": None
                }).eq("album_id", int(alb["id"])).execute()
                supabase.table("albums").delete().eq("id", int(alb["id"])).execute()
                st.session_state.timbre_case_sel = None
                st.session_state.case_vide_sel = None
                st.success("Album supprimé et timbres remis en non classés !")
                rafraichir_donnees()

        if page_sel == 1:
            page_gauche, page_droite = None, 1
        elif page_sel % 2 == 0:
            page_gauche = page_sel
            page_droite = page_sel + 1 if (page_sel + 1) <= max_p else None
        else:
            page_gauche = page_sel - 1
            page_droite = page_sel

        sous_alb = df_coll[df_coll["album_id"] == alb["id"]] if not df_coll.empty else pd.DataFrame()
        if not sous_alb.empty:
            qtes_alb = sous_alb["quantite"].fillna(1)
            cote_tot_alb = (sous_alb["cote_unitaire_brute"].fillna(0) * qtes_alb).sum()
            val_tot_alb = (sous_alb["valeur_unitaire_estimee"].fillna(0) * qtes_alb).sum()
            st.info(f"📒 **Total {nom_sel}** ({int(qtes_alb.sum())} timbres rangés) : Cote brute **{cote_tot_alb:,.2f} €** | Valeur estimée **{val_tot_alb:,.2f} €**".replace(",", " "))


        st.caption("Cliquez sur un timbre pour voir sa fiche ou sur une case vide (L-C) pour y ranger un timbre | 🟢 Collection | 🟠 Variété | 🔵 À échanger")

        if "timbre_case_sel" not in st.session_state:
            st.session_state.timbre_case_sel = None
        if "case_vide_sel" not in st.session_state:
            st.session_state.case_vide_sel = None

        def dessiner_page(col_conteneur, num_page):
            with col_conteneur:
                if num_page is None:
                    st.markdown(
                        "<div style='border:2px dashed #ccc; border-radius:8px; padding:40px; text-align:center; color:#888; background:#fafafa;'>"
                        "📖 Couverture intérieure</div>",
                        unsafe_allow_html=True
                    )
                    return

                sous = df_coll[
                    (df_coll["album_id"] == alb["id"]) & (df_coll["page"] == num_page)
                ] if not df_coll.empty else pd.DataFrame()

                if not sous.empty:
                    qtes = sous["quantite"].fillna(1)
                    cote_p = (sous["cote_unitaire_brute"].fillna(0) * qtes).sum()
                    val_p = (sous["valeur_unitaire_estimee"].fillna(0) * qtes).sum()
                    st.markdown(
                        f"#### 📄 Page {num_page} — "
                        f"<span style='font-size:14px; font-weight:normal; color:#2e7d32;'>"
                        f"Cote brute : <b>{cote_p:,.2f} €</b> | Valeur : <b>{val_p:,.2f} €</b></span>",
                        unsafe_allow_html=True
                    )
                else:
                    st.markdown(f"#### 📄 Page {num_page}")

                grille = {}
                if not sous.empty:
                    for _, r in sous.iterrows():
                        if pd.notna(r["ligne"]) and pd.notna(r["colonne"]):
                            grille[(int(r["ligne"]), int(r["colonne"]))] = r

                for l_idx in range(1, int(alb["nb_lignes"]) + 1):
                    cols = st.columns(int(alb["nb_colonnes"]))
                    for c_idx in range(1, int(alb["nb_colonnes"]) + 1):
                        r_case = grille.get((l_idx, c_idx))
                        if r_case is not None:
                            badge = "🟠" if r_case["est_variete"] else ("🔵" if r_case["a_echanger"] else "🟢")
                            label_btn = f"{badge} {r_case['numero_yt']} ({r_case['type_timbre']})"
                            if cols[c_idx - 1].button(label_btn, key=f"case_{alb['id']}_{num_page}_{l_idx}_{c_idx}", use_container_width=True):
                                st.session_state.timbre_case_sel = int(r_case["id"])
                                st.session_state.case_vide_sel = None
                        else:
                            if cols[c_idx - 1].button(f"{l_idx}-{c_idx}", key=f"vide_{alb['id']}_{num_page}_{l_idx}_{c_idx}", use_container_width=True):
                                st.session_state.case_vide_sel = (int(alb["id"]), int(num_page), int(l_idx), int(c_idx))
                                st.session_state.timbre_case_sel = None

        col_g, col_d = st.columns(2, gap="large")
        dessiner_page(col_g, page_gauche)
        dessiner_page(col_d, page_droite)
        if st.session_state.case_vide_sel is not None:
            alb_id_v, page_v, ligne_v, col_v = st.session_state.case_vide_sel
            if alb_id_v == int(alb["id"]):
                st.divider()
                h1, h2 = st.columns([4, 1])
                h1.subheader(f"📥 Ranger un timbre — Page {page_v}, Ligne {ligne_v}, Case {col_v}")
                if h2.button("✖️ Fermer", use_container_width=True):
                    st.session_state.case_vide_sel = None
                    st.rerun()

                df_non_classes = df_coll[df_coll["album_id"].isna()].copy() if not df_coll.empty else pd.DataFrame()
                if df_non_classes.empty:
                    st.info("Tous les timbres de votre collection sont déjà classés dans un album !")
                else:
                    df_non_classes = df_non_classes.sort_values(by=["timbre_id", "id"], ascending=[True, True]).reset_index(drop=True)
                    options_timbres = {
                        f"N° {r['numero_yt']} ({r['annee']}) — {r['titre']} [{r['type_timbre']} | {r['etat']}] (ID #{int(r['id'])})": int(r["id"])
                        for _, r in df_non_classes.iterrows()
                    }
                    choix_t = st.selectbox("Choisir ou rechercher un timbre non classé (ordre croissant Y&T)", list(options_timbres.keys()), key="sel_timbre_non_classe")
                    id_t_sel = options_timbres[choix_t]
                    t_edit = df_non_classes[df_non_classes["id"] == id_t_sel].iloc[0]

                    types_list = ["**", "*", "O"]
                    etats_list = ["Très bon", "Bon", "Abîmé"]

                    with st.form(f"form_ranger_case_{id_t_sel}"):
                        st.caption("Vérifiez ou modifiez les caractéristiques du timbre avant de valider son placement :")
                        e1, e2, e3 = st.columns(3)
                        new_type = e1.selectbox("Type", types_list, index=types_list.index(t_edit["type_timbre"]))
                        new_etat = e2.selectbox("État", etats_list, index=etats_list.index(t_edit["etat"]))
                        new_qte = e3.number_input("Quantité", min_value=1, value=int(t_edit["quantite"]), step=1)

                        e4, e5, e6 = st.columns([1.2, 1.5, 2.3])
                        new_var = e4.checkbox("Variété (cote manuelle)", value=bool(t_edit["est_variete"]))
                        val_cote_man = float(t_edit["cote_manuelle"]) if pd.notna(t_edit["cote_manuelle"]) else 0.0
                        new_cote_man = e5.number_input("Cote manuelle brute (€)", min_value=0.0, value=val_cote_man, step=1.0)
                        new_ech = e6.checkbox("À échanger / vendre", value=bool(t_edit["a_echanger"]))

                        val_notes = str(t_edit["notes"]) if pd.notna(t_edit["notes"]) else ""
                        new_notes = st.text_input("Commentaire personnalisé", value=val_notes)

                        if st.form_submit_button("✅ Enregistrer les modifications et placer dans cette case", type="primary"):
                            supabase.table("ma_collection").update({
                                "type_timbre": new_type,
                                "etat": new_etat,
                                "quantite": int(new_qte),
                                "est_variete": bool(new_var),
                                "cote_manuelle": float(new_cote_man) if new_var else None,
                                "a_echanger": bool(new_ech),
                                "notes": new_notes.strip() or None,
                                "album_id": alb_id_v,
                                "page": page_v,
                                "ligne": ligne_v,
                                "colonne": col_v
                            }).eq("id", id_t_sel).execute()
                            st.session_state.case_vide_sel = None
                            st.session_state.timbre_case_sel = id_t_sel
                            st.success("Timbre mis à jour et rangé à cet emplacement !")
                            rafraichir_donnees()


        if st.session_state.timbre_case_sel is not None and not df_coll.empty:
            match = df_coll[df_coll["id"] == st.session_state.timbre_case_sel]
            if not match.empty:
                t_det = match.iloc[0]
                id_det = int(t_det["id"])
                st.divider()
                h1, h2 = st.columns([4, 1])
                h1.subheader(f"🔎 Fiche du timbre — N° {t_det['numero_yt']} ({t_det['annee']}) — {t_det['titre']}")
                if h2.button("✖️ Fermer", key="close_fiche_alb", use_container_width=True):
                    st.session_state.timbre_case_sel = None
                    st.rerun()

                m1, m2, m3 = st.columns(3)
                m1.metric("Emplacement", f"P.{int(t_det['page'])} — L.{int(t_det['ligne'])} — C.{int(t_det['colonne'])}")
                m2.metric("Cote brute", f"{float(t_det['cote_unitaire_brute']):,.2f} €".replace(",", " "))
                m3.metric("Valeur estimée", f"{float(t_det['valeur_unitaire_estimee']):,.2f} €".replace(",", " "))

                types_list = ["**", "*", "O"]
                etats_list = ["Très bon", "Bon", "Abîmé"]

                with st.form(f"form_edit_case_alb_{id_det}"):
                    st.caption("Modifier les caractéristiques de ce timbre rangé :")
                    e1, e2, e3 = st.columns(3)
                    new_type = e1.selectbox("Type", types_list, index=types_list.index(t_det["type_timbre"]))
                    new_etat = e2.selectbox("État", etats_list, index=etats_list.index(t_det["etat"]))
                    new_qte = e3.number_input("Quantité", min_value=1, value=int(t_det["quantite"]), step=1)

                    e4, e5, e6 = st.columns([1.2, 1.5, 2.3])
                    new_var = e4.checkbox("Variété (cote manuelle)", value=bool(t_det["est_variete"]))
                    val_cote_man = float(t_det["cote_manuelle"]) if pd.notna(t_det["cote_manuelle"]) else 0.0
                    new_cote_man = e5.number_input("Cote manuelle brute (€)", min_value=0.0, value=val_cote_man, step=1.0)
                    new_ech = e6.checkbox("À échanger / vendre", value=bool(t_det["a_echanger"]))

                    val_notes = str(t_det["notes"]) if pd.notna(t_det["notes"]) else ""
                    new_notes = st.text_input("Commentaire personnalisé", value=val_notes)

                    b_save, b_retirer = st.columns([2, 1.2])
                    if b_save.form_submit_button("💾 Enregistrer les modifications", type="primary"):
                        supabase.table("ma_collection").update({
                            "type_timbre": new_type,
                            "etat": new_etat,
                            "quantite": int(new_qte),
                            "est_variete": bool(new_var),
                            "cote_manuelle": float(new_cote_man) if new_var else None,
                            "a_echanger": bool(new_ech),
                            "notes": new_notes.strip() or None
                        }).eq("id", id_det).execute()
                        st.success("Timbre mis à jour !")
                        rafraichir_donnees()

                    if b_retirer.form_submit_button("📤 Retirer de l'album"):
                        supabase.table("ma_collection").update({
                            "album_id": None,
                            "page": None,
                            "ligne": None,
                            "colonne": None
                        }).eq("id", id_det).execute()
                        st.session_state.timbre_case_sel = None
                        st.success("Timbre retiré de l'album (remis en non classé) !")
                        rafraichir_donnees()
# ONGLET 4 : OPPORTUNITÉS D'ACHAT / AMÉLIORATION
with tab5:
    st.subheader("Assistant d'acquisition et d'amélioration")
    ordre_etat = {"Abîmé": 1, "Bon": 2, "Très bon": 3}

    c1, c2, c3 = st.columns(3)
    etat_vise = c1.selectbox("État visé", ["Très bon", "Bon", "Abîmé"])
    type_vise = c2.selectbox("Type visé", ["**", "*", "O"])
    budget_max = c3.number_input("Budget / cote max (€)", min_value=0.0, value=100.0, step=10.0)

    col_cote = "cote_neuf_sc" if type_vise == "**" else ("cote_neuf_ac" if type_vise == "*" else "cote_oblitere")

    if not df_cat.empty and not df_cotes.empty:
        dernieres = df_cotes.sort_values("annee_cote").groupby("timbre_id").last().reset_index()
        df_opp = pd.merge(df_cat, dernieres[["timbre_id", col_cote]], left_on="id", right_on="timbre_id", how="left")
        df_opp[col_cote] = df_opp[col_cote].fillna(0.0)

        meilleur_etat_par_timbre = {}
        if not df_coll.empty:
            for _, r in df_coll.iterrows():
                tid = r["timbre_id"]
                niv = ordre_etat.get(r["etat"], 0)
                if niv > meilleur_etat_par_timbre.get(tid, 0):
                    meilleur_etat_par_timbre[tid] = niv

        niv_vise = ordre_etat[etat_vise]
        lignes_opp = []
        for _, r in df_opp.iterrows():
            cote_val = float(r[col_cote])
            if cote_val <= 0 or cote_val > budget_max:
                continue
            niv_actuel = meilleur_etat_par_timbre.get(r["id"], 0)
            if niv_actuel < niv_vise:
                statut = "Absent" if niv_actuel == 0 else "À améliorer"
                lignes_opp.append({
                    "N° Y&T": r["numero_yt"],
                    "Année": r["annee"],
                    "Titre": r["titre"],
                    "Statut": statut,
                    f"Cote {type_vise} (€)": cote_val
                })

        df_res = pd.DataFrame(lignes_opp)
        st.write(f"**{len(df_res)} opportunité(s) trouvée(s)**")
        if not df_res.empty:
            st.dataframe(df_res, use_container_width=True, hide_index=True)

# ONGLET 5 : CATALOGUE, COTES & GRAPHIQUES
with tab6:
    mode_cote = st.radio(
        "Mode de suivi des cotes :",
        ["📅 Par année complète (ex. 1940–2014)", "🔖 Par timbre individuel (Y&T)"],
        horizontal=True
    )
    st.divider()

    if mode_cote == "📅 Par année complète (ex. 1940–2014)":
        st.subheader("Suivi des cotes par année complète")
        col_an_sel, col_an_vide = st.columns([1.5, 2.5])
        annee_em = col_an_sel.number_input(
            "Année d'émission choisie",
            min_value=1849, max_value=2030, value=1960, step=1
        )

        sub_an = df_cotes_an[df_cotes_an["annee_emission"] == annee_em].sort_values("annee_cote") if not df_cotes_an.empty else pd.DataFrame()

        with st.form("form_cote_annee_complete"):
            st.caption(f"Saisir ou mettre à jour la cote de l'année complète **{int(annee_em)}** à une date donnée :")
            ca1, ca2, ca3, ca4 = st.columns(4)
            an_cote_global = ca1.number_input("Année de cote", min_value=1900, max_value=2035, value=2026, step=1)
            c_an_sc = ca2.number_input("Cote ** (€)", min_value=0.0, value=0.0, step=1.0)
            c_an_ac = ca3.number_input("Cote * (€)", min_value=0.0, value=0.0, step=1.0)
            c_an_o = ca4.number_input("Cote O (€)", min_value=0.0, value=0.0, step=1.0)
            notes_an = st.text_input("Remarque optionnelle (ex. hors blocs, avec poste aérienne...)")

            if st.form_submit_button("💾 Enregistrer la cote de l'année"):
                supabase.table("cotes_annees_completes").upsert({
                    "annee_emission": int(annee_em),
                    "annee_cote": int(an_cote_global),
                    "cote_neuf_sc": float(c_an_sc),
                    "cote_neuf_ac": float(c_an_ac),
                    "cote_oblitere": float(c_an_o),
                    "notes": notes_an.strip() or None
                }, on_conflict="annee_emission,annee_cote").execute()
                st.success(f"Cote de l'année {int(annee_em)} (cote {int(an_cote_global)}) enregistrée !")
                rafraichir_donnees()

        if not sub_an.empty:
            st.subheader(f"📈 Évolution de la cote de l'année complète {int(annee_em)}")
            chart_an = sub_an.set_index("annee_cote")[["cote_neuf_sc", "cote_neuf_ac", "cote_oblitere"]]
            chart_an.columns = ["Neuf **", "Neuf *", "Oblitéré O"]
            st.line_chart(chart_an)

            df_tab_an = sub_an[["annee_cote", "cote_neuf_sc", "cote_neuf_ac", "cote_oblitere", "notes"]].copy()
            df_tab_an["Var. ** (€)"] = df_tab_an["cote_neuf_sc"].diff().fillna(0.0)
            df_tab_an.columns = ["Année cote", "Neuf ** (€)", "Neuf * (€)", "Oblitéré O (€)", "Remarque", "Écart ** (€)"]
            st.dataframe(df_tab_an, use_container_width=True, hide_index=True)

            del1, del2 = st.columns([2, 1])
            an_suppr = del1.selectbox("Supprimer une année de cote enregistrée", sub_an["annee_cote"].tolist(), key="del_an_comp")
            if del2.button("🗑️ Supprimer cette date", key="btn_del_an_comp"):
                supabase.table("cotes_annees_completes").delete().eq("annee_emission", int(annee_em)).eq("annee_cote", int(an_suppr)).execute()
                st.success("Date supprimée.")
                rafraichir_donnees()
        else:
            st.info(f"Aucune cote enregistrée pour l'année complète {int(annee_em)}.")

    else:
        st.subheader("Ajouter ou mettre à jour une cote (historique 40+ ans)")
        if not df_cat.empty:
            options_t = {f"N° {r['numero_yt']} — {r['titre']}": int(r['id']) for _, r in df_cat.iterrows()}
            with st.form("form_cote_hist"):
                c1, c2, c3, c4, c5 = st.columns([3, 1, 1, 1, 1])
                t_label = c1.selectbox("Timbre", list(options_t.keys()))
                an_c = c2.number_input("Année cote", min_value=1900, max_value=2035, value=2026)
                c_sc = c3.number_input("Cote **", min_value=0.0, value=0.0)
                c_ac = c4.number_input("Cote *", min_value=0.0, value=0.0)
                c_o = c5.number_input("Cote O", min_value=0.0, value=0.0)
                if st.form_submit_button("💾 Enregistrer la cote"):
                    tid = options_t[t_label]
                    supabase.table("cotes_annuelles").upsert({
                        "timbre_id": tid,
                        "annee_cote": int(an_c),
                        "cote_neuf_sc": float(c_sc),
                        "cote_neuf_ac": float(c_ac),
                        "cote_oblitere": float(c_o)
                    }, on_conflict="timbre_id,annee_cote").execute()
                    st.success("Cote enregistrée !")
                    rafraichir_donnees()

            st.subheader("Courbe d'évolution des cotes")
            t_curve = st.selectbox("Sélectionner un timbre pour le graphique", list(options_t.keys()), key="curve_sel")
            tid_curve = options_t[t_curve]

            if not df_cotes.empty:
                sub_c = df_cotes[df_cotes["timbre_id"] == tid_curve].sort_values("annee_cote")
                if not sub_c.empty:
                    chart_df = sub_c.set_index("annee_cote")[["cote_neuf_sc", "cote_neuf_ac", "cote_oblitere"]]
                    chart_df.columns = ["Neuf **", "Neuf *", "Oblitéré O"]
                    st.line_chart(chart_df)

                    df_tab_c = sub_c[["annee_cote", "cote_neuf_sc", "cote_neuf_ac", "cote_oblitere"]].copy()
                    df_tab_c["Var. ** (€)"] = df_tab_c["cote_neuf_sc"].diff().fillna(0.0)
                    df_tab_c.columns = ["Année cote", "Neuf ** (€)", "Neuf * (€)", "Oblitéré O (€)", "Écart ** (€)"]
                    st.dataframe(df_tab_c, use_container_width=True, hide_index=True)
                else:
                    st.info("Aucune cote enregistrée pour ce timbre.")
