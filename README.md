# Proyecto MAS4LinguMail

MAS4LinguMail es un Sistema Multiagente (MAS) diseñado para automatizar la gestión, comprensión y respuesta de correos electrónicos. Utiliza una arquitectura de grafos de estado para orquestar diferentes agentes de IA especializados. Además, integra un sistema *Human-in-the-Loop* (HITL) que permite a un supervisor humano revisar, editar y aprobar las respuestas antes de su envío final.

## Características y Flujo de Trabajo

El sistema está compuesto por una serie de nodos que se ejecutan de manera secuencial o condicional:

* **Agente Detector de Idioma:** Lee el correo entrante e infiere automáticamente el idioma original del remitente.
* **Agente Resumidor:** Sintetiza el contenido del correo para facilitar su lectura rápida.
* **Agente Redactor:** Genera una propuesta de respuesta profesional en el idioma original, sin el uso de *placeholders*. Es capaz de reescribir la respuesta iterativamente si recibe feedback del usuario.
* **Agente Traductor:** Se activa condicionalmente si el idioma del usuario difiere del idioma original del correo. Traduce el contenido, el resumen y la propuesta de respuesta para facilitar la revisión del operador.
* **Nodo de Aprobación (HITL):** Interrumpe la ejecución del flujo y guarda el estado en memoria. Muestra las versiones al usuario (originales y traducidas) y espera una decisión: aprobar el envío o rechazar aportando instrucciones de corrección.

## Tecnologías Utilizadas

* **LangGraph & LangChain:** Para la orquestación del flujo de trabajo, la gestión de memoria y la definición de los agentes.
* **Streamlit:** Para la interfaz gráfica de usuario interactiva y la visualización en tiempo real.
* **MermaidJS:** Para renderizar de manera nativa el mapa del grafo y el progreso de los nodos.
* **OpenRouter:** Como proveedor principal para interactuar con diversos LLMs (como GPT-4o, Claude, Llama, Gemini, Mistral, etc.).

## Configuración Previa

El proyecto requiere un archivo `.env` en el directorio raíz para cargar las variables de entorno necesarias para conectar con los modelos.

```env
OPENROUTER_API_KEY=tu_clave_api_aqui
DEFAULT_MODEL=openrouter/free
```

## Instalación y uso

```bash
git clone https://github.com/Skoolzon3/MAS4LinguMail
uv sync
.\.venv\Scripts\activate
```

### Ejecución por terminal

```bash
python main.py [-h] [-m MODEL] -f FILE [--lang LANG]
```

### Ejecución con Interfaz Gráfica (Web UI)

```bash
python -m streamlit run ui.py
```

## Más información

Proyecto realizado por Pablo Fernández González para el curso **Construcción de agentes autónomos con IA [ING-202] [2025/2026]** del **Plan de Generación de Talento Digital**.
