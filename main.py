import os
import argparse
from dotenv import load_dotenv
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.checkpoint.memory import MemorySaver

load_dotenv()

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "openrouter/free")

class State(TypedDict):
    correo_recibido: str
    idioma_original: str
    idioma_usuario: str
    modelo_llm: str
    resumen_original: Optional[str]
    respuesta_original: Optional[str]
    correo_traducido: Optional[str]
    resumen_traducido: Optional[str]
    respuesta_traducida: Optional[str]
    aprobado_por_usuario: bool
    feedback_usuario: Optional[str]
    tokens_nodo_actual: int

def extraer_tokens(response) -> int:
    if hasattr(response, 'usage_metadata') and response.usage_metadata:
        return response.usage_metadata.get('total_tokens', 0)
    if hasattr(response, 'response_metadata') and 'token_usage' in response.response_metadata:
        return response.response_metadata['token_usage'].get('total_tokens', 0)
    return 0

def agente_resumen(state: State) -> dict:
    llm = ChatOpenAI(
        base_url="https://openrouter.ai/api/v1",
        model=state.get("modelo_llm", DEFAULT_MODEL),
        temperature=0
    )
    prompt = f"You are an expert assistant. Summarize the provided email. IMPORTANT: You must write the summary strictly in the following language: {state.get('idioma_original')}."
    sys_msg = SystemMessage(content=prompt)
    human_msg = HumanMessage(content=f"CORREO RECIBIDO:\n\n{state.get('correo_recibido', '')}")
    response = llm.invoke([sys_msg, human_msg])
    return {"resumen_original": response.content, "tokens_nodo_actual": extraer_tokens(response)}

def agente_respuesta(state: State) -> dict:
    llm = ChatOpenAI(
        base_url="https://openrouter.ai/api/v1",
        model=state.get("modelo_llm", DEFAULT_MODEL),
        temperature=0.7
    )
    prompt = f"You are an expert email assistant. Write a professional and concise reply to the provided email. Write a single response and avoid using placeholders. Do NOT use placeholders. Do NOT hallucinate information. Do NOT use fake information. IMPORTANT: You must write the reply strictly in the following language: {state.get('idioma_original')}."
    
    if state.get("feedback_usuario"):
        borrador_rechazado = state.get("respuesta_original", "")
        prompt += f"\n\nWARNING: The user rejected your previous draft:\n\n\"{borrador_rechazado}\"\n\nThey requested the following changes: {state.get('feedback_usuario')}. Rewrite the response strictly applying this feedback. Remember to output the response in {state.get('idioma_original')}."
        
    sys_msg = SystemMessage(content=prompt)
    human_msg = HumanMessage(content=f"CORREO RECIBIDO:\n\n{state.get('correo_recibido', '')}")
    response = llm.invoke([sys_msg, human_msg])
    
    return {"respuesta_original": response.content, "tokens_nodo_actual": extraer_tokens(response)}

def agente_traduccion(state: State) -> dict:
    llm = ChatOpenAI(
        base_url="https://openrouter.ai/api/v1",
        model=state.get("modelo_llm", DEFAULT_MODEL),
        temperature=0
    )
    idioma_destino = state.get("idioma_usuario")
    def traducir(texto: str):
        if not texto:
            return "", 0
        sys_msg = SystemMessage(content=f"You are a professional translator. Translate the provided text into the following language: {idioma_destino}. Return ONLY the translation, without any additional text, explanations, or quotes.")
        human_msg = HumanMessage(content=f"TEXTO A TRADUCIR:\n\n{texto}")
        response = llm.invoke([sys_msg, human_msg])
        return response.content, extraer_tokens(response)
    
    correo_traducido, tokens_correo = traducir(state.get("correo_recibido"))
    resumen_traducido, tokens_resumen = traducir(state.get("resumen_original"))
    respuesta_traducida, tokens_respuesta = traducir(state.get("respuesta_original"))
    
    return {
        "correo_traducido": correo_traducido,
        "resumen_traducido": resumen_traducido,
        "respuesta_traducida": respuesta_traducida,
        "tokens_nodo_actual": tokens_correo + tokens_resumen + tokens_respuesta
    }

def agente_detector_idioma(state: State) -> dict:
    llm = ChatOpenAI(
        base_url="https://openrouter.ai/api/v1",
        model=state.get("modelo_llm", DEFAULT_MODEL),
        temperature=0
    )
    prompt = """You are an expert language classifier. 
    Analyze the provided text and reply ONLY with the name of the language in Spanish (e.g., 'inglés', 'francés', 'español', 'alemán', 'italiano', 'chino'). 
    Do not provide explanations, punctuation, or any extra text, just the language name in Spanish."""
    sys_msg = SystemMessage(content=prompt)
    human_msg = HumanMessage(content=f"TEXTO A ANALIZAR:\n\n{state.get('correo_recibido', '')}")
    response = llm.invoke([sys_msg, human_msg])
    idioma_detectado = response.content.strip().lower()
    return {"idioma_original": idioma_detectado}

def nodo_aprobacion_usuario(state: State) -> dict:
    return {}

def enviar_correo(state: State) -> dict:
    print("\n" + "="*40)
    print("ENVIANDO CORREO...")
    print("="*40)
    print(state.get("respuesta_original"))
    print("="*40 + "\n")
    return {}

def decidir_traduccion(state: State) -> str:
    if state.get("idioma_original") != state.get("idioma_usuario"):
        return "agente_traduccion"
    return "nodo_aprobacion_usuario"

def evaluar_aprobacion(state: State) -> str:
    if state.get("aprobado_por_usuario"):
        return "enviar_correo"
    return "agente_respuesta"

workflow = StateGraph(State)
workflow.add_node("agente_detector_idioma", agente_detector_idioma)
workflow.add_node("agente_resumen", agente_resumen)
workflow.add_node("agente_respuesta", agente_respuesta)
workflow.add_node("agente_traduccion", agente_traduccion)
workflow.add_node("nodo_aprobacion_usuario", nodo_aprobacion_usuario)
workflow.add_node("enviar_correo", enviar_correo)
workflow.add_edge(START, "agente_detector_idioma")
workflow.add_edge("agente_detector_idioma", "agente_resumen")
workflow.add_edge("agente_resumen", "agente_respuesta")
workflow.add_conditional_edges(
    "agente_respuesta",
    decidir_traduccion,
    {
        "agente_traduccion": "agente_traduccion",
        "nodo_aprobacion_usuario": "nodo_aprobacion_usuario"
    }
)
workflow.add_edge("agente_traduccion", "nodo_aprobacion_usuario")
workflow.add_conditional_edges(
    "nodo_aprobacion_usuario",
    evaluar_aprobacion,
    {
        "enviar_correo": "enviar_correo",
        "agente_respuesta": "agente_respuesta"
    }
)
workflow.add_edge("enviar_correo", END)

memory = MemorySaver()
app = workflow.compile(checkpointer=memory, interrupt_before=["nodo_aprobacion_usuario"])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-m", "--model", type=str, default=DEFAULT_MODEL)
    parser.add_argument("-f", "--file", type=str, required=True)
    parser.add_argument("--lang", type=str, default="español")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"Error: El archivo {args.file} no existe.")
        return

    with open(args.file, "r", encoding="utf-8") as file:
        correo_texto = file.read()

    estado_inicial = {
        "correo_recibido": correo_texto,
        "idioma_original": "",
        "idioma_usuario": args.lang,
        "modelo_llm": args.model,
        "aprobado_por_usuario": False,
        "feedback_usuario": None
    }

    config = {"configurable": {"thread_id": "terminal_thread"}}

    print("\n" + "="*40)
    print("🚀 INICIANDO WORKFLOW MULTIAGENTE")
    print("="*40 + "\n")

    for evento in app.stream(estado_inicial, config=config):
        for nombre_nodo in evento.keys():
            print(f"✅ Nodo ejecutado: [{nombre_nodo}]")

    estado = app.get_state(config)
    
    while estado.next and "nodo_aprobacion_usuario" in estado.next:
        resumen = estado.values.get("resumen_traducido") or estado.values.get("resumen_original")
        respuesta = estado.values.get("respuesta_traducida") or estado.values.get("respuesta_original")
        
        print("\n" + "="*40)
        print("INTERVENCIÓN HUMANA REQUERIDA")
        print("="*40)
        print(f"\nResumen del correo:\n{resumen}\n")
        print(f"Propuesta de respuesta:\n{respuesta}\n")
        
        decision = input("¿Aprobar y Enviar? (s/n): ").strip().lower()
        
        if decision == 's':
            app.update_state(config, {"aprobado_por_usuario": True, "feedback_usuario": None})
        else:
            feedback = input("Introduce el feedback para reescribir: ")
            app.update_state(config, {"aprobado_por_usuario": False, "feedback_usuario": feedback})
            
        for evento in app.stream(None, config=config):
            for nombre_nodo in evento.keys():
                print(f"✅ Nodo ejecutado: [{nombre_nodo}]")
                
        estado = app.get_state(config)

    print("\n" + "="*40)
    print("🏁 WORKFLOW FINALIZADO")
    print("="*40 + "\n")

if __name__ == "__main__":
    main()