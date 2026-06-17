import streamlit as st
import datetime
import streamlit.components.v1 as components
import time
import uuid
from main import app

def render_colored_box(title, content, bg_color):
    html = f"""
    <div style="background-color: {bg_color}; padding: 1rem; border-radius: 0.5rem; margin-bottom: 1rem; color: #1f2937; white-space: pre-wrap; border: 1px solid rgba(0,0,0,0.1);">
        <strong>{title}</strong><br><br>{content}
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

def render_grafo_mermaid(nodo_activo=None):
    mermaid_code = """
    graph TD
        START((START)) --> agente_detector_idioma
        agente_detector_idioma --> agente_resumen
        agente_resumen --> agente_respuesta
        agente_respuesta -.->|Traducir| agente_traduccion
        agente_respuesta -.->|No traducir| nodo_aprobacion_usuario
        agente_traduccion --> nodo_aprobacion_usuario
        nodo_aprobacion_usuario -.->|Aprobado| enviar_correo
        nodo_aprobacion_usuario -.->|Rechazado| agente_respuesta
        enviar_correo --> END((END))
    """
    if nodo_activo:
        mermaid_code += f"\n    style {nodo_activo} fill:#4CAF50,color:white,stroke:#2E7D32,stroke-width:4px"
        
    html = f"""
    <script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script>
    <script>mermaid.initialize({{ startOnLoad: true }});</script>
    <div class="mermaid" style="display: flex; justify-content: center; font-family: sans-serif;">
        {mermaid_code}
    </div>
    """
    return html

st.set_page_config(page_title="MAS Correo Automático", layout="wide")

if "historial" not in st.session_state:
    st.session_state.historial = []
if "historial_guardado" not in st.session_state:
    st.session_state.historial_guardado = False
if "flow_state" not in st.session_state:
    st.session_state.flow_state = "init"
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "nodos_ejecutados" not in st.session_state:
    st.session_state.nodos_ejecutados = []
if "tokens_totales" not in st.session_state:
    st.session_state.tokens_totales = 0
if "start_time" not in st.session_state:
    st.session_state.start_time = 0
if "log_mensajes" not in st.session_state:
    st.session_state.log_mensajes = []
if "drafts_orig" not in st.session_state:
    st.session_state.drafts_orig = []
if "drafts_trad" not in st.session_state:
    st.session_state.drafts_trad = []
if "feedback_counter" not in st.session_state:
    st.session_state.feedback_counter = 0

st.title("🤖 MAS4LinguMail 🗣️💌")

tab1, tab2 = st.tabs(["✨ Nuevo Workflow", "📜 Historial de Workflows"])

config = {"configurable": {"thread_id": st.session_state.thread_id}}


COLOR_ORIG = "#b9ffd2"
COLOR_TRAD = "#ffdaa9"
MAIL_COLOR_TRAD = "#e6ceff"
MAIL_COLOR_ORIG = "#bae4ff"

with tab1:
    if st.session_state.flow_state == "init":
        st.header("Configurar y Lanzar")
        with st.form("workflow_form"):
            correo = st.text_area("Correo Recibido:", value="Hello, the server is down and we need urgent assistance to restart the database.")
            idioma_usu = st.text_input("Tu Idioma (para traducir el sistema si es necesario):", value="español")
            modelo = st.selectbox("Modelo a utilizar:", ["openrouter/free", "qwen/qwen3-235b-a22b-2507", "deepseek/deepseek-chat-v3-0324", "meta-llama/llama-3.1-8b-instruct", "arcee-ai/trinity-mini", "google/gemma-3n-e4b-it"])
            submitted = st.form_submit_button("🚀 Iniciar Workflow")

        if submitted:
            st.session_state.initial_state = {
                "correo_recibido": correo,
                "idioma_original": "",
                "idioma_usuario": idioma_usu,
                "modelo_llm": modelo,
                "aprobado_por_usuario": False,
                "feedback_usuario": None
            }
            st.session_state.flow_state = "running"
            st.session_state.nodos_ejecutados = []
            st.session_state.tokens_totales = 0
            st.session_state.log_mensajes = []
            st.session_state.drafts_orig = []
            st.session_state.drafts_trad = []
            st.session_state.feedback_counter = 0
            st.session_state.start_time = time.time()
            st.session_state.historial_guardado = False
            st.rerun()

    elif st.session_state.flow_state in ["running", "resuming"]:
        st.subheader("Progreso en Tiempo Real ⏱️")
        grafo_ui = st.empty()
        progreso_ui = st.empty()
        
        input_data = st.session_state.initial_state if st.session_state.flow_state == "running" else None
        t_ultimo_nodo = time.time()

        siguientes_pre = app.get_state(config).next
        texto_pre = "\n\n".join(st.session_state.log_mensajes)
        if siguientes_pre:
            texto_pre += "\n\n" + "\n\n".join([f"💡 Ejecutando: **{n}**..." for n in siguientes_pre])
        elif st.session_state.flow_state == "running":
            texto_pre += "\n\n💡 Iniciando agentes..."
            
        if texto_pre.strip():
            progreso_ui.info(texto_pre.strip())

        for evento in app.stream(input_data, config=config):
            t_ahora = time.time()
            t_nodo = round(t_ahora - t_ultimo_nodo, 2)
            t_ultimo_nodo = t_ahora
            
            for nombre_nodo, actualizacion in evento.items():
                st.session_state.nodos_ejecutados.append(nombre_nodo)
                
                if isinstance(actualizacion, dict):
                    tok_nodo = actualizacion.get("tokens_nodo_actual", 0)
                elif isinstance(actualizacion, tuple) and len(actualizacion) > 0:
                    tok_nodo = actualizacion[0].get("tokens_nodo_actual", 0) if isinstance(actualizacion[0], dict) else 0
                else:
                    tok_nodo = 0
                
                st.session_state.tokens_totales += tok_nodo
                
                st.session_state.log_mensajes.append(f"✅ Ejecutado: **{nombre_nodo}** (⏱️ {t_nodo}s | 🪙 {tok_nodo} tokens)")
                
                siguientes = app.get_state(config).next
                
                texto_mostrar = "\n\n".join(st.session_state.log_mensajes)
                if siguientes and "nodo_aprobacion_usuario" not in siguientes:
                    texto_mostrar += "\n\n" + "\n\n".join([f"💡 Ejecutando: **{n}**..." for n in siguientes])
                
                with grafo_ui:
                    components.html(render_grafo_mermaid(nombre_nodo), height=800, scrolling=True)
                progreso_ui.info(texto_mostrar)

        state_snapshot = app.get_state(config)
        if state_snapshot.next and "nodo_aprobacion_usuario" in state_snapshot.next:
            st.session_state.flow_state = "waiting_approval"
            st.rerun()
        else:
            st.session_state.flow_state = "finished"
            st.rerun()

    elif st.session_state.flow_state == "waiting_approval":
        st.subheader("Intervención Humana Requerida")
        components.html(render_grafo_mermaid("nodo_aprobacion_usuario"), height=800, scrolling=True)
        
        state_snapshot = app.get_state(config)
        current_state = state_snapshot.values
        
        idioma_orig = current_state.get("idioma_original", "")
        idioma_usu = current_state.get("idioma_usuario", "")
        resumen_trad = current_state.get("resumen_traducido")
        
        if not st.session_state.drafts_orig or st.session_state.drafts_orig[-1] != current_state.get("respuesta_original"):
            st.session_state.drafts_orig.append(current_state.get("respuesta_original"))
            st.session_state.drafts_trad.append(current_state.get("respuesta_traducida"))

        correo_orig = current_state.get("correo_recibido") or st.session_state.initial_state.get("correo_recibido", "")
        correo_trad = current_state.get("correo_traducido") or current_state.get("email_traducido") or current_state.get("correo_recibido_traducido")

        st.write("### Correo Recibido")
        if correo_trad:
            col_c1, col_c2 = st.columns(2)
            with col_c1:
                render_colored_box(f"Original ({idioma_orig}):", correo_orig, MAIL_COLOR_ORIG)
            with col_c2:
                render_colored_box(f"Traducción ({idioma_usu}):", correo_trad, MAIL_COLOR_TRAD)
        else:
            render_colored_box(f"Original ({idioma_orig}):", correo_orig, MAIL_COLOR_ORIG)

        
        st.write("### Resumen del correo")
        if resumen_trad:
            col1, col2 = st.columns(2)
            with col1:
                render_colored_box(f"Original ({idioma_orig}):", current_state.get('resumen_original'), MAIL_COLOR_ORIG)
            with col2:
                render_colored_box(f"Traducción ({idioma_usu}):", resumen_trad, MAIL_COLOR_TRAD)
        else:
            render_colored_box(f"Resumen del correo ({idioma_orig}):", current_state.get('resumen_original'), MAIL_COLOR_ORIG)

        color_orig = COLOR_ORIG
        color_trad = COLOR_TRAD

        for i, (d_orig, d_trad) in enumerate(zip(st.session_state.drafts_orig, st.session_state.drafts_trad)):
            st.write(f"### Propuesta de respuesta {i+1}")
            if d_trad:
                col3, col4 = st.columns(2)
                with col3:
                    render_colored_box(f"A enviar ({idioma_orig}):", d_orig, color_orig)
                with col4:
                    render_colored_box(f"Traducción ({idioma_usu}):", d_trad, color_trad)
            else:
                render_colored_box(f"Propuesta a enviar ({idioma_orig}):", d_orig, color_orig)
        
        with st.form(key=f"approval_form_{st.session_state.feedback_counter}"):
            decision = st.radio("Acción:", ["Aprobar y Enviar", "Rechazar y Reescribir"])
            feedback = st.text_area("Feedback (obligatorio si rechazas):")
            
            if st.form_submit_button("Confirmar"):
                aprobado = (decision == "Aprobar y Enviar")
                app.update_state(
                    config, 
                    {"aprobado_por_usuario": aprobado, "feedback_usuario": feedback if not aprobado else None}
                )
                if not aprobado:
                    st.session_state.feedback_counter += 1
                st.session_state.flow_state = "resuming"
                st.rerun()

    elif st.session_state.flow_state == "finished":
        st.subheader("Workflow Completado")
        components.html(render_grafo_mermaid("END"), height=800, scrolling=True)
        
        texto_final = "\n\n".join(st.session_state.log_mensajes)
        st.info(texto_final)
        
        t_total = round(time.time() - st.session_state.start_time, 2)
        st.success(f"🎉 Workflow finalizado en {t_total}s con {st.session_state.tokens_totales} tokens.")
        
        state_snapshot = app.get_state(config)
        current_state = state_snapshot.values
        
        idioma_orig = current_state.get("idioma_original", "")
        idioma_usu = current_state.get("idioma_usuario", "")
        resumen_trad = current_state.get("resumen_traducido")

        if not st.session_state.historial_guardado:
            st.session_state.historial.append({
                "fecha": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "correo": current_state.get("correo_recibido", ""),
                "respuesta": st.session_state.drafts_orig[-1] if st.session_state.drafts_orig else current_state.get("respuesta_original", ""),
                "respuesta_traducida": st.session_state.drafts_trad[-1] if st.session_state.drafts_trad else current_state.get("respuesta_traducida", None),
                "idioma_usuario": idioma_usu,
                "ruta": st.session_state.nodos_ejecutados.copy(),
                "tokens": st.session_state.tokens_totales
            })
            st.session_state.historial_guardado = True

        correo_orig = current_state.get("correo_recibido") or st.session_state.initial_state.get("correo_recibido", "")
        correo_trad = current_state.get("correo_traducido") or current_state.get("email_traducido") or current_state.get("correo_recibido_traducido")

        st.write("### Correo Recibido")
        if correo_trad:
            col_c1, col_c2 = st.columns(2)
            with col_c1:
                render_colored_box(f"Original ({idioma_orig}):", correo_orig, MAIL_COLOR_ORIG)
            with col_c2:
                render_colored_box(f"Traducción ({idioma_usu}):", correo_trad, MAIL_COLOR_TRAD)
        else:
            render_colored_box(f"Original ({idioma_orig}):", correo_orig, MAIL_COLOR_ORIG)

        if resumen_trad:
            st.write("### Resumen Final")
            col1, col2 = st.columns(2)
            with col1:
                render_colored_box(f"Original ({idioma_orig}):", current_state.get('resumen_original'), MAIL_COLOR_ORIG)
            with col2:
                render_colored_box(f"Traducción ({idioma_usu}):", resumen_trad, MAIL_COLOR_TRAD)
        else:
            st.write(f"### Resumen Final ({idioma_orig})")
            render_colored_box(f"Resumen del correo ({idioma_orig}):", current_state.get('resumen_original'), MAIL_COLOR_ORIG)

        
        color_orig = COLOR_ORIG
        color_trad = COLOR_TRAD

        for i, (d_orig, d_trad) in enumerate(zip(st.session_state.drafts_orig, st.session_state.drafts_trad)):
            st.write(f"### Propuesta de respuesta {i+1}")
            if i == len(st.session_state.drafts_orig) - 1:
                st.write("**Esta es la propuesta final que se envió.**")
                color_orig = "#3dfcd0"
                color_trad = "#ffdc41"

            if d_trad:
                col3, col4 = st.columns(2)
                with col3:
                    render_colored_box(f"Correo enviado ({idioma_orig}):", d_orig, color_orig)
                with col4:
                    render_colored_box(f"Traducción del correo enviado ({idioma_usu}):", d_trad, color_trad)
            else:
                st.write(f"### Correo enviado ({idioma_orig})")
                render_colored_box(f"Propuesta a enviar ({idioma_orig}):", d_orig, color_orig)
        
        if st.button("Iniciar Nuevo Workflow"):
            st.session_state.flow_state = "init"
            st.session_state.thread_id = str(uuid.uuid4())
            st.rerun()

with tab2:
    st.header("Historial de Ejecuciones")
    if not st.session_state.historial:
        st.info("Aún no se ha ejecutado ningún workflow en esta sesión.")
    else:
        for idx, item in enumerate(reversed(st.session_state.historial)):
            with st.expander(f"Ejecución {len(st.session_state.historial) - idx} - {item['fecha']}"):
                st.write("**Correo recibido:**", item["correo"])
                st.write(f"**Idioma del usuario:** {item.get('idioma_usuario', 'No especificado')}")
                st.write("**Respuesta enviada (Original):**", item["respuesta"])
                if item.get("respuesta_traducida"):
                    st.write("**Traducción de la respuesta enviada:**", item["respuesta_traducida"])
                st.caption(f"Nodos ejecutados: {' ➔ '.join(item['ruta'])}")
                st.caption(f"Tokens utilizados: {item['tokens']}")