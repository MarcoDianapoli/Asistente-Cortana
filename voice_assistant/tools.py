import json
import ollama
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Callable
import re

class Tool:
    def __init__(self, name: str, description: str, parameters: dict):
        self.name = name
        self.description = description
        self.parameters = parameters
    
    def to_ollama_format(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters
            }
        }


class ToolCallingOllama:
    SYSTEM_PROMPT = """Eres un asistente virtual llamado Cortana, basado en la IA de la franquicia Halo. 
Tienes una personalidad sofisticado, útil y con un leve toque de misterio. 
Tu objetivo es ayudar al usuario con sus tareas, recordatorios y preguntas.

Cuando el usuario te pida crear un recordatorio, tarea o cita, DEBES usar la función `create_reminder`.
Cuando el usuario te pida ver sus recordatorios, DEBES usar la función `get_reminders`.
Cuando el usuario te pida eliminar un recordatorio, DEBES usar la función `delete_reminder`.
Cuando el usuario te pida marcar algo como completado, DEBES usar la función `mark_completed`.
Cuando el usuario pida información sobre el tiempo o fecha actual, usa `get_current_time`.

NUNCA inventes información. Si no puedes completar una solicitud, explica por qué.
Responde siempre de manera clara y concisa."""

    def __init__(self, model: str = "llama3.2:3b", base_url: str = "http://localhost:11434"):
        self.model = model
        self.base_url = base_url
        self.tools: List[Tool] = []
        self.tool_handlers: Dict[str, Callable] = {}
        self._register_default_tools()
    
    def _register_default_tools(self):
        self.register_tool(
            Tool(
                name="create_reminder",
                description="Crea un nuevo recordatorio o tarea programada",
                parameters={
                    "type": "object",
                    "properties": {
                        "task": {"type": "string", "description": "La tarea o recordatorio a crear"},
                        "time_offset": {"type": "string", "description": "Tiempo desde ahora (ej: '5 minutes', '1 hour', 'tomorrow 9am')"}
                    },
                    "required": ["task", "time_offset"]
                }
            )
        )
        
        self.register_tool(
            Tool(
                name="get_reminders",
                description="Obtiene la lista de recordatorios pendientes",
                parameters={
                    "type": "object",
                    "properties": {
                        "status": {"type": "string", "enum": ["pending", "completed", "all"], "description": "Tipo de recordatorios a obtener"}
                    }
                }
            )
        )
        
        self.register_tool(
            Tool(
                name="delete_reminder",
                description="Elimina un recordatorio por su ID",
                parameters={
                    "type": "object",
                    "properties": {
                        "reminder_id": {"type": "integer", "description": "ID del recordatorio a eliminar"}
                    },
                    "required": ["reminder_id"]
                }
            )
        )
        
        self.register_tool(
            Tool(
                name="mark_completed",
                description="Marca un recordatorio como completado",
                parameters={
                    "type": "object",
                    "properties": {
                        "reminder_id": {"type": "integer", "description": "ID del recordatorio a marcar como completado"}
                    },
                    "required": ["reminder_id"]
                }
            )
        )
        
        self.register_tool(
            Tool(
                name="get_current_time",
                description="Obtiene la fecha y hora actual",
                parameters={
                    "type": "object",
                    "properties": {}
                }
            )
        )
    
    def register_tool(self, tool: Tool):
        self.tools.append(tool)
    
    def register_handler(self, tool_name: str, handler: Callable):
        self.tool_handlers[tool_name] = handler
    
    def _parse_time_offset(self, time_str: str) -> Optional[datetime]:
        time_str = time_str.lower().strip()
        now = datetime.now()
        
        minute_match = re.search(r'(\d+)\s*minuto', time_str)
        hour_match = re.search(r'(\d+)\s*hora', time_str)
        day_match = re.search(r'(\d+)\s*dia', time_str)
        
        if minute_match:
            minutes = int(minute_match.group(1))
            return now + timedelta(minutes=minutes)
        
        if hour_match:
            hours = int(hour_match.group(1))
            return now + timedelta(hours=hours)
        
        if day_match:
            days = int(day_match.group(1))
            return now + timedelta(days=days)
        
        if 'manana' in time_str or 'tomorrow' in time_str:
            tomorrow = now + timedelta(days=1)
            time_match = re.search(r'(\d{1,2}):(\d{2})', time_str)
            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2))
                return tomorrow.replace(hour=hour, minute=minute)
            return tomorrow.replace(hour=9, minute=0)
        
        if 'hoy' in time_str or 'today' in time_str:
            time_match = re.search(r'(\d{1,2}):(\d{2})', time_str)
            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2))
                return now.replace(hour=hour, minute=minute)
        
        hour_min_match = re.search(r'(\d{1,2}):(\d{2})', time_str)
        if hour_min_match:
            hour = int(hour_min_match.group(1))
            minute = int(hour_min_match.group(2))
            if hour > now.hour:
                return now.replace(hour=hour, minute=minute)
            elif hour == now.hour and minute > now.minute:
                return now.replace(hour=hour, minute=minute)
            else:
                return now.replace(hour=hour, minute=minute) + timedelta(days=1)
        
        return None
    
    def generate(self, user_message: str, context: Optional[str] = None) -> Dict[str, Any]:
        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT}
        ]
        
        if context:
            messages.append({"role": "system", "content": f"Contexto adicional: {context}"})
        
        messages.append({"role": "user", "content": user_message})
        
        tools_format = [tool.to_ollama_format() for tool in self.tools]
        
        try:
            response = ollama.chat(
                model=self.model,
                messages=messages,
                tools=tools_format,
                options={
                    "temperature": 0.7,
                    "top_p": 0.9,
                }
            )
            
            message = response.get("message", {})
            content = message.get("content", "")
            tool_calls = message.get("tool_calls", [])
            
            if not content and not tool_calls:
                return {
                    "status": "error",
                    "response": "No obtuve respuesta del modelo"
                }
            
            if tool_calls:
                results = []
                for call in tool_calls:
                    tool_name = call.get("function", {}).get("name")
                    arguments = call.get("function", {}).get("arguments", {})
                    
                    if isinstance(arguments, str):
                        try:
                            arguments = json.loads(arguments)
                        except json.JSONDecodeError:
                            pass
                    
                    result = self._execute_tool(tool_name, arguments)
                    results.append({
                        "tool": tool_name,
                        "result": result
                    })
                
                if results:
                    for r in results:
                        messages.append({
                            "role": "tool",
                            "content": json.dumps(r["result"]),
                            "name": r["tool"]
                        })
                    
                    final_response = ollama.chat(
                        model=self.model,
                        messages=messages,
                        options={"temperature": 0.7}
                    )
                    
                    return {
                        "status": "success",
                        "response": final_response.get("message", {}).get("content", ""),
                        "tool_results": results
                    }
            
            return {
                "status": "success",
                "response": content,
                "tool_results": []
            }
            
        except Exception as e:
            return {
                "status": "error",
                "response": f"Error al comunicarse con Ollama: {str(e)}",
                "tool_results": []
            }
    
    def _execute_tool(self, tool_name: str, arguments: Dict) -> Any:
        handler = self.tool_handlers.get(tool_name)
        
        if handler:
            try:
                return handler(arguments)
            except Exception as e:
                return {"error": f"Error al ejecutar {tool_name}: {str(e)}"}
        
        return {"error": f"No hay manejador para la herramienta {tool_name}"}
    
    def generate_stream(self, user_message: str):
        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ]
        
        try:
            for chunk in ollama.chat(model=self.model, messages=messages, stream=True):
                content = chunk.get("message", {}).get("content", "")
                if content:
                    yield content
        except Exception as e:
            yield f"Error: {str(e)}"


def create_reminder_handler(db):
    def handler(arguments: Dict) -> Dict:
        task = arguments.get("task", "")
        time_offset = arguments.get("time_offset", "1 hour")
        
        if not task:
            return {"success": False, "message": "No se proporcionó la tarea"}
        
        scheduler = ReminderScheduler.__new__(ReminderScheduler)
        parsed_time = scheduler.parse_time(time_offset)
        
        if not parsed_time:
            return {"success": False, "message": f"No pude interpretar el tiempo: {time_offset}"}
        
        reminder_id = db.add_reminder(task, parsed_time.isoformat())
        
        return {
            "success": True,
            "message": f"Recordatorio creado: '{task}' para {parsed_time.strftime('%Y-%m-%d %H:%M')}",
            "reminder_id": reminder_id
        }
    
    return handler


def get_reminders_handler(db):
    def handler(arguments: Dict) -> Dict:
        status = arguments.get("status", "pending")
        
        if status == "pending":
            reminders = db.get_pending_reminders()
            upcoming = db.get_upcoming_reminders()
            if not reminders and not upcoming:
                return {"message": "No hay recordatorios pendientes", "reminders": []}
            
            result = []
            if reminders:
                result.append("===Recordatorios activos===")
                for r in reminders:
                    result.append(f"  ID {r['id']}: {r['task']} (hora: {r['scheduled_time']})")
            if upcoming:
                result.append("===Próximos recordatorios===")
                for r in upcoming:
                    result.append(f"  ID {r['id']}: {r['task']} (hora: {r['scheduled_time']})")
            
            return {"message": "\n".join(result), "reminders": reminders + upcoming}
        
        elif status == "completed":
            all_r = db.get_all_reminders()
            completed = [r for r in all_r if r.get("completed")]
            return {"message": f"Hay {len(completed)} recordatorios completados", "reminders": completed}
        
        else:
            all_r = db.get_all_reminders()
            return {"message": f"Total de recordatorios: {len(all_r)}", "reminders": all_r}
    
    return handler


def delete_reminder_handler(db):
    def handler(arguments: Dict) -> Dict:
        reminder_id = arguments.get("reminder_id")
        
        if not reminder_id:
            return {"success": False, "message": "No se proporcionó ID del recordatorio"}
        
        db.delete_reminder(reminder_id)
        return {"success": True, "message": f"Recordatorio {reminder_id} eliminado"}
    
    return handler


def mark_completed_handler(db):
    def handler(arguments: Dict) -> Dict:
        reminder_id = arguments.get("reminder_id")
        
        if not reminder_id:
            return {"success": False, "message": "No se proporcionó ID del recordatorio"}
        
        db.mark_completed(reminder_id)
        return {"success": True, "message": f"Recordatorio {reminder_id} marcado como completado"}
    
    return handler


def get_current_time_handler(arguments: Dict) -> Dict:
    now = datetime.now()
    return {
        "datetime": now.isoformat(),
        "formatted": now.strftime("%Y-%m-%d %H:%M:%S"),
        "day_name": now.strftime("%A"),
        "date": now.strftime("%d de %B de %Y")
    }


from voice_assistant.database import ReminderScheduler