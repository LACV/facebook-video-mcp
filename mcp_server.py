"""
MCP Server para subir videos programados a Facebook Pages.
Soporta: títulos, descripciones, hashtags automáticos, programación inteligente,
distribución automática y control de duplicados con historial.
"""

import os
import sys
import json
import hashlib
import requests
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone
from pathlib import Path
from mcp.server.fastmcp import FastMCP

# Cargar variables de entorno
load_dotenv()

FACEBOOK_PAGE_ID = os.getenv("FACEBOOK_PAGE_ID")
FACEBOOK_PAGE_TOKEN = os.getenv("FACEBOOK_PAGE_TOKEN")
GRAPH_API_VERSION = "v25.0"
BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{FACEBOOK_PAGE_ID}"

# Historial de videos subidos
HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "upload_history.json")

# Crear el servidor MCP
mcp = FastMCP("facebook-video-upload", json_response=True)


def get_access_token():
    """Obtener el token de acceso de Facebook."""
    if not FACEBOOK_PAGE_TOKEN:
        raise ValueError(
            "FACEBOOK_PAGE_TOKEN no está configurado. "
            "Verifica el archivo .env"
        )
    return FACEBOOK_PAGE_TOKEN


def get_video_hash(file_path):
    """Generar un hash único basado en la ruta y tamaño del archivo."""
    stat = os.stat(file_path)
    content = f"{file_path}:{stat.st_size}:{stat.st_mtime}".encode('utf-8')
    return hashlib.md5(content).hexdigest()


def load_history():
    """Cargar el historial de subidas."""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {"uploads": [], "videos": {}}
    return {"uploads": [], "videos": {}}


def save_history(history):
    """Guardar el historial de subidas."""
    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def is_video_already_uploaded(file_path):
    """Verificar si un video ya fue subido anteriormente."""
    history = load_history()
    video_hash = get_video_hash(file_path)
    
    # Buscar por hash
    if video_hash in history.get("videos", {}):
        upload_info = history["videos"][video_hash]
        return {
            "already_uploaded": True,
            "upload_date": upload_info.get("upload_date"),
            "scheduled_time": upload_info.get("scheduled_time"),
            "facebook_video_id": upload_info.get("facebook_video_id"),
            "title": upload_info.get("title"),
            "message": f"Este video ya fue subido el {upload_info.get('upload_date')}"
        }
    
    # Buscar por ruta exacta
    for upload in history.get("uploads", []):
        if upload.get("file_path") == file_path:
            return {
                "already_uploaded": True,
                "upload_date": upload.get("upload_date"),
                "scheduled_time": upload.get("scheduled_time"),
                "facebook_video_id": upload.get("facebook_video_id"),
                "title": upload.get("title"),
                "message": f"Este video ya fue subido el {upload.get('upload_date')}"
            }
    
    return {"already_uploaded": False}


def save_upload_to_history(file_path, title, facebook_video_id, scheduled_time, status):
    """Guardar la información de una subida en el historial."""
    history = load_history()
    video_hash = get_video_hash(file_path)
    
    # Guardar por hash
    history["videos"][video_hash] = {
        "file_path": file_path,
        "title": title,
        "facebook_video_id": facebook_video_id,
        "scheduled_time": scheduled_time,
        "upload_date": datetime.now(timezone.utc).isoformat(),
        "status": status
    }
    
    # Guardar en lista de uploads
    history["uploads"].append({
        "file_path": file_path,
        "title": title,
        "facebook_video_id": facebook_video_id,
        "scheduled_time": scheduled_time,
        "upload_date": datetime.now(timezone.utc).isoformat(),
        "status": status
    })
    
    save_history(history)


def read_txt_file(file_path):
    """Leer un archivo .txt y devolver su contenido."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read().strip()
    except Exception:
        return None


def get_scheduled_videos():
    """Obtener lista de videos programados en la página."""
    access_token = get_access_token()
    url = f"{BASE_URL}/videos"
    params = {
        'access_token': access_token,
        'fields': 'id,title,scheduled_publish_time,status,created_time',
        'limit': 50
    }
    
    try:
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        result = response.json()
        
        scheduled = []
        for video in result.get('data', []):
            if video.get('status') in ['scheduled', 'published']:
                scheduled.append({
                    'id': video.get('id'),
                    'title': video.get('title', 'Sin título'),
                    'scheduled_publish_time': video.get('scheduled_publish_time'),
                    'status': video.get('status')
                })
        
        return scheduled
    
    except Exception:
        return []


def calculate_next_available_slot(scheduled_videos, min_gap_hours=2):
    """Calcular la próxima hora disponible basada en videos ya programados."""
    now = datetime.now(timezone.utc)
    
    if not scheduled_videos:
        next_slot = now.replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)
        return next_slot
    
    # Obtener horarios de videos futuros programados
    future_slots = []
    for video in scheduled_videos:
        sched_time = video.get('scheduled_publish_time')
        if sched_time:
            try:
                ts = int(sched_time)
                dt = datetime.fromtimestamp(ts, tz=timezone.utc)
                if dt > now:
                    future_slots.append(dt)
            except (ValueError, TypeError, OSError):
                pass
    
    if not future_slots:
        next_slot = now.replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)
        return next_slot
    
    future_slots.sort()
    
    # Encontrar el siguiente hueco disponible
    for i in range(len(future_slots) - 1):
        current = future_slots[i]
        next_video = future_slots[i + 1]
        gap = (next_video - current).total_seconds() / 3600
        
        if gap >= min_gap_hours:
            candidate = current + timedelta(hours=min_gap_hours)
            if candidate > now:
                return candidate
    
    last_video = future_slots[-1]
    return last_video + timedelta(hours=min_gap_hours)


def distribute_videos_count(count, start_date=None, min_gap_hours=2):
    """Distribuir N videos a lo largo de varios días con horarios específicos."""
    now = datetime.now(timezone.utc)
    
    if start_date is None:
        start_date = now.replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)
    
    # Horarios fijos para 5 videos: 10AM, 2PM, 4PM, 6PM, 8PM
    scheduled_hours = [10, 14, 16, 18, 20]
    
    scheduled_times = []
    for i in range(count):
        hour = scheduled_hours[i] if i < len(scheduled_hours) else start_date.hour + (i - len(scheduled_hours) + 1) * min_gap_hours
        scheduled_times.append(start_date.replace(hour=hour))
    
    return scheduled_times


def generate_title_from_path(file_path):
    """Generar un título legible a partir del nombre del archivo."""
    path = Path(file_path)
    name = path.stem
    
    title = name.replace('_', ' ').title()
    return title


def generate_description_from_txt(file_path, max_sentences=3, max_chars=280):
    """Generar descripción resumida desde el archivo .txt si existe, sino desde el título."""
    txt_path = str(file_path).rsplit('.', 1)[0] + '.txt'
    content = read_txt_file(txt_path)
    
    if content:
        # Limpiar el texto y unir líneas
        text = content.replace('\n', ' ').strip()
        
        # Dividir en oraciones por punto seguido de espacio o punto final
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        # Tomar las primeras N oraciones que sumen hasta max_chars
        summary = []
        total_len = 0
        for sentence in sentences:
            if total_len + len(sentence) > max_chars:
                # Agregar solo hasta llegar al límite
                remaining = max_chars - total_len - 3
                if remaining > 20:
                    summary.append(sentence[:remaining].rstrip('.!?') + "...")
                break
            # Limpiar punto final para evitar dobles puntos
            clean_sentence = sentence.rstrip('.!?')
            summary.append(clean_sentence)
            total_len += len(clean_sentence) + 2
            if len(summary) >= max_sentences:
                break
        
        description = ". ".join(summary)
        if not description.endswith('.') and not description.endswith('...'):
            description += "."
        
        return description
    
    # Si no hay .txt, generar descripción desde el título
    title = generate_title_from_path(file_path)
    return f"Escucha esta reflexión: {title}. Una historia que te hará pensar."


def generate_hashtags_from_title(title):
    """Generar hashtags automáticos basados en el título del video."""
    # Palabras clave comunes para el nicho de reflexiones
    common_tags = ["reflexión", "historia", "pensamiento", "vida", "emoción"]
    
    # Convertir título a hashtags
    # Eliminar acentos y caracteres especiales
    import re
    clean_title = re.sub(r'[^\w\s]', '', title.lower())
    clean_title = re.sub(r'[áàâä]', 'a', clean_title)
    clean_title = re.sub(r'[éèêë]', 'e', clean_title)
    clean_title = re.sub(r'[íìîï]', 'i', clean_title)
    clean_title = re.sub(r'[óòôö]', 'o', clean_title)
    clean_title = re.sub(r'[úùûü]', 'u', clean_title)
    
    # Tomar las 2-3 palabras principales del título
    words = [w for w in clean_title.split() if len(w) > 3]
    title_hashtags = [f"#{w.capitalize()}" for w in words[:2]]
    
    # Combinar con tags comunes
    all_hashtags = title_hashtags + common_tags[:3]
    
    # Limitar a 5 hashtags
    return ",".join(all_hashtags[:5])


def generate_description_and_hashtags(file_path, title):
    """Generar descripción y hashtags automáticamente."""
    description = generate_description_from_txt(file_path)
    hashtags = generate_hashtags_from_title(title)
    return description, hashtags


@mcp.tool()
async def facebook_upload_video(
    file_path: str,
    title: str = "",
    description: str = "",
    primary_hashtags: str = "",
    scheduled_publish_time: str = "",
    published: bool = False
) -> dict:
    """
    Sube un video a una página de Facebook y lo programa para publicar.
    
    Args:
        file_path: Ruta absoluta al archivo de video (mp4, mov, avi, etc.)
        title: Título del video. Si no se proporciona, se genera desde el nombre del archivo.
        description: Descripción del video. Si no se proporciona, se busca en .txt o se genera automáticamente.
        primary_hashtags: Hashtags separados por coma. Si no se proporcionan, se generan automáticamente.
        scheduled_publish_time: Fecha/hora de programación en formato ISO 8601.
                               Si no se proporciona, se programa automáticamente.
        published: Si es True, publica inmediatamente. Si es False, programa la publicación.
    
    Returns:
        Dict con el video_id, status y URL del video subido.
    """
    # Validar que el archivo existe
    if not os.path.isfile(file_path):
        return {
            "error": f"El archivo no existe: {file_path}",
            "status": "failed"
        }
    
    # Validar que el archivo sea un video
    video_extensions = ['.mp4', '.mov', '.avi', '.wmv', '.flv', '.mkv', '.webm']
    _, ext = os.path.splitext(file_path)
    if ext.lower() not in video_extensions:
        return {
            "error": f"Formato de archivo no válido: {ext}. Formatos soportados: {', '.join(video_extensions)}",
            "status": "failed"
        }
    
    # Verificar si ya fue subido
    duplicate_check = is_video_already_uploaded(file_path)
    if duplicate_check["already_uploaded"]:
        return {
            "already_uploaded": True,
            "upload_date": duplicate_check["upload_date"],
            "scheduled_time": duplicate_check["scheduled_time"],
            "facebook_video_id": duplicate_check["facebook_video_id"],
            "title": duplicate_check["title"],
            "message": duplicate_check["message"],
            "status": "duplicate"
        }
    
    # Generar título si no se proporcionó
    if not title:
        title = generate_title_from_path(file_path)
    
    # Generar descripción si no se proporcionó
    if not description:
        description = generate_description_from_txt(file_path)
    
    # Generar hashtags si no se proporcionaron
    if not primary_hashtags:
        primary_hashtags = generate_hashtags_from_title(title)
    
    access_token = get_access_token()
    url = f"{BASE_URL}/videos"
    
    # Calcular horario si no se proporcionó
    scheduled_timestamp = None
    if scheduled_publish_time:
        try:
            scheduled_time = datetime.fromisoformat(scheduled_publish_time)
            scheduled_timestamp = int(scheduled_time.timestamp())
        except (ValueError, TypeError):
            return {
                "error": "Formato de fecha inválido. Usa formato ISO 8601 (ej: 2026-05-25T15:00:00-05:00)",
                "status": "failed"
            }
    elif not published:
        scheduled_videos = get_scheduled_videos()
        next_slot = calculate_next_available_slot(scheduled_videos)
        scheduled_timestamp = int(next_slot.timestamp())
        scheduled_publish_time = next_slot.isoformat()
    
    try:
        with open(file_path, 'rb') as video_file:
            files = {
                'source': (os.path.basename(file_path), video_file, 'video/mp4')
            }
            data = {
                'access_token': access_token,
                'title': title,
                'description': description,
                'published': str(published).lower(),
            }
            
            if primary_hashtags:
                data['primary_hashtags'] = primary_hashtags
            
            if scheduled_timestamp and not published:
                data['scheduled_publish_time'] = scheduled_timestamp
            
            response = requests.post(url, files=files, data=data, timeout=300)
            response.raise_for_status()
            
            result = response.json()
            video_id = result.get('id')
            
            if not video_id:
                return {
                    "error": "No se recibió un video_id de Facebook",
                    "response": result,
                    "status": "failed"
                }
            
            # Guardar en historial
            save_upload_to_history(file_path, title, video_id, scheduled_publish_time, "scheduled" if not published else "published")
            
            video_url = f"https://www.facebook.com/facebook/videos/{video_id}/"
            
            return {
                "video_id": video_id,
                "video_url": video_url,
                "title": title,
                "description": description[:200] + "..." if len(description) > 200 else description,
                "primary_hashtags": primary_hashtags,
                "published": published,
                "scheduled_publish_time": scheduled_publish_time,
                "status": "queued" if not published else "published",
                "message": f"Video subido exitosamente. Programado para: {scheduled_publish_time}"
            }
    
    except FileNotFoundError:
        return {
            "error": f"Archivo no encontrado: {file_path}",
            "status": "failed"
        }
    except requests.exceptions.HTTPError as e:
        return {
            "error": f"Error HTTP de Facebook: {e}",
            "status": "failed"
        }
    except requests.exceptions.RequestException as e:
        return {
            "error": f"Error de conexión: {e}",
            "status": "failed"
        }
    except Exception as e:
        return {
            "error": f"Error inesperado: {str(e)}",
            "status": "failed"
        }


@mcp.tool()
async def facebook_get_video_status(video_id: str) -> dict:
    """
    Consulta el estado de subida de un video en Facebook.
    
    Args:
        video_id: El ID del video cuyo estado se desea consultar.
    
    Returns:
        Dict con el estado actual de la subida y procesamiento del video.
    """
    access_token = get_access_token()
    url = f"{BASE_URL}/{video_id}"
    params = {
        'access_token': access_token,
        'fields': 'id,title,description,status,upload_status,source,embeddable,created_time,permalink_url,thumbnail_url'
    }
    
    try:
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        
        result = response.json()
        upload_status = result.get('upload_status', {})
        
        return {
            "video_id": video_id,
            "title": result.get('title', 'Sin título'),
            "status": result.get('status', 'unknown'),
            "upload_status": {
                "upload_step": upload_status.get('upload_step', 0),
                "total_steps": upload_status.get('total_steps', 0),
                "video_id": upload_status.get('video_id', video_id)
            },
            "embeddable": result.get('embeddable', False),
            "permalink_url": result.get('permalink_url', ''),
            "created_time": result.get('created_time', ''),
            "message": (
                f"Estado: {result.get('status', 'unknown')}. "
                f"Paso de subida: {upload_status.get('upload_step', 0)}/{upload_status.get('total_steps', 0)}"
            )
        }
    
    except requests.exceptions.HTTPError as e:
        return {
            "error": f"Error HTTP: {e}",
            "status": "failed"
        }
    except requests.exceptions.RequestException as e:
        return {
            "error": f"Error de conexión: {e}",
            "status": "failed"
        }
    except Exception as e:
        return {
            "error": f"Error inesperado: {str(e)}",
            "status": "failed"
        }


@mcp.tool()
async def facebook_list_pages() -> dict:
    """
    Lista las páginas de Facebook accesibles con el token actual.
    
    Returns:
        Dict con la lista de páginas y sus IDs.
    """
    user_token = get_access_token()
    user_id_url = "https://graph.facebook.com/me"
    
    try:
        user_response = requests.get(
            user_id_url,
            params={'access_token': user_token},
            timeout=30
        )
        user_response.raise_for_status()
        user_data = user_response.json()
        user_id = user_data.get('id')
        
        pages_url = f"https://graph.facebook.com/{user_id}/accounts"
        pages_response = requests.get(
            pages_url,
            params={
                'access_token': user_token,
                'fields': 'id,name,access_token,category'
            },
            timeout=30
        )
        pages_response.raise_for_status()
        
        pages_data = pages_response.json()
        pages = pages_data.get('data', [])
        
        return {
            "user_id": user_id,
            "user_name": user_data.get('name', 'Unknown'),
            "pages": [
                {
                    "id": page['id'],
                    "name": page['name'],
                    "category": page.get('category', 'N/A'),
                    "has_access_token": bool(page.get('access_token'))
                }
                for page in pages
            ],
            "total_pages": len(pages)
        }
    
    except requests.exceptions.HTTPError as e:
        return {
            "error": f"Error HTTP: {e}",
            "status": "failed"
        }
    except requests.exceptions.RequestException as e:
        return {
            "error": f"Error de conexión: {e}",
            "status": "failed"
        }
    except Exception as e:
        return {
            "error": f"Error inesperado: {str(e)}",
            "status": "failed"
        }


@mcp.tool()
async def facebook_list_scheduled_videos() -> dict:
    """
    Lista los videos programados y publicados en la página.
    
    Returns:
        Dict con la lista de videos programados y la próxima hora disponible.
    """
    access_token = get_access_token()
    url = f"{BASE_URL}/videos"
    params = {
        'access_token': access_token,
        'fields': 'id,title,scheduled_publish_time,status,created_time',
        'limit': 50
    }
    
    try:
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        result = response.json()
        
        videos = []
        for video in result.get('data', []):
            status = video.get('status', 'unknown')
            sched_time = video.get('scheduled_publish_time')
            
            formatted_time = None
            if sched_time:
                try:
                    ts = int(sched_time)
                    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
                    formatted_time = dt.strftime('%Y-%m-%d %H:%M UTC')
                except (ValueError, TypeError, OSError):
                    formatted_time = sched_time
            
            videos.append({
                "id": video.get('id'),
                "title": video.get('title', 'Sin título'),
                "scheduled_time": formatted_time,
                "status": status
            })
        
        now = datetime.now(timezone.utc)
        future_videos = [v for v in videos if v['scheduled_time'] and v['scheduled_time'] > now.strftime('%Y-%m-%d')]
        
        next_available = calculate_next_available_slot(future_videos)
        
        return {
            "scheduled_videos": sorted(videos, key=lambda x: x['scheduled_time'] or ''),
            "total_scheduled": len([v for v in videos if v['status'] in ['scheduled', 'published']]),
            "next_available_slot": next_available.strftime('%Y-%m-%d %H:%M UTC'),
            "message": f"Próximo horario disponible: {next_available.strftime('%Y-%m-%d %H:%M UTC')}"
        }
    
    except requests.exceptions.HTTPError as e:
        return {
            "error": f"Error HTTP: {e}",
            "status": "failed"
        }
    except requests.exceptions.RequestException as e:
        return {
            "error": f"Error de conexión: {e}",
            "status": "failed"
        }
    except Exception as e:
        return {
            "error": f"Error inesperado: {str(e)}",
            "status": "failed"
        }


@mcp.tool()
async def facebook_check_duplicates(video_paths: list) -> dict:
    """
    Verifica cuáles videos ya fueron subidos anteriormente.
    
    Args:
        video_paths: Lista de rutas absolutas a los archivos de video.
    
    Returns:
        Dict con el estado de cada video (subido o no).
    """
    results = {
        "total": len(video_paths),
        "already_uploaded": [],
        "not_uploaded": []
    }
    
    for file_path in video_paths:
        check = is_video_already_uploaded(file_path)
        if check["already_uploaded"]:
            results["already_uploaded"].append({
                "file_path": file_path,
                "title": check["title"],
                "upload_date": check["upload_date"],
                "scheduled_time": check["scheduled_time"],
                "facebook_video_id": check["facebook_video_id"]
            })
        else:
            results["not_uploaded"].append({"file_path": file_path})
    
    return results


@mcp.tool()
async def facebook_get_upload_history() -> dict:
    """
    Muestra el historial completo de videos subidos.
    
    Returns:
        Dict con el historial de todas las subidas realizadas.
    """
    history = load_history()
    
    uploads = history.get("uploads", [])
    
    # Ordenar por fecha de subida (más reciente primero)
    uploads_sorted = sorted(uploads, key=lambda x: x.get("upload_date", ""), reverse=True)
    
    return {
        "total_uploads": len(uploads_sorted),
        "uploads": uploads_sorted[:50]  # Máximo 50 entradas
    }


@mcp.tool()
async def facebook_batch_schedule_videos(
    video_paths: list,
    primary_hashtags: str = "",
    start_time: str = "",
    gap_hours: float = 2.0,
    published: bool = False
) -> dict:
    """
    Programa múltiples videos en la página de Facebook con distribución automática de horarios.
    
    Args:
        video_paths: Lista de rutas absolutas a los archivos de video.
        primary_hashtags: Hashtags separados por coma. Si no se proporcionan, se generan automáticamente.
        start_time: Fecha/hora de inicio en formato ISO 8601.
                   Si no se proporciona, se empieza desde el próximo horario disponible.
        gap_hours: Horas mínimo entre cada video (por defecto: 2 horas).
        published: Si es True, publica todos inmediatamente. Si es False, programa los videos.
    
    Returns:
        Dict con el resultado de cada video subido y los horarios asignados.
    """
    access_token = get_access_token()
    url = f"{BASE_URL}/videos"
    
    results = []
    errors = []
    skipped = []
    
    # Verificar duplicados
    files_to_upload = []
    for file_path in video_paths:
        if not os.path.isfile(file_path):
            errors.append({"video": file_path, "error": f"Archivo no encontrado: {file_path}"})
            continue
        
        check = is_video_already_uploaded(file_path)
        if check["already_uploaded"]:
            skipped.append({
                "video": file_path,
                "reason": check["message"],
                "upload_date": check["upload_date"],
                "scheduled_time": check["scheduled_time"]
            })
            continue
        
        files_to_upload.append(file_path)
    
    # Calcular horarios distribuidos
    if start_time:
        try:
            start_dt = datetime.fromisoformat(start_time)
        except (ValueError, TypeError):
            return {
                "error": "Formato de fecha inválido. Usa formato ISO 8601 (ej: 2026-05-25T10:00:00-05:00)",
                "status": "failed"
            }
    else:
        scheduled_videos = get_scheduled_videos()
        start_dt = calculate_next_available_slot(scheduled_videos, min_gap_hours=gap_hours)
    
    scheduled_times = distribute_videos_count(len(files_to_upload), start_dt, gap_hours)
    
    for i, file_path in enumerate(files_to_upload):
        title = generate_title_from_path(file_path)
        
        # Generar descripción y hashtags automáticamente
        if not primary_hashtags:
            primary_hashtags_for_video = generate_hashtags_from_title(title)
        else:
            primary_hashtags_for_video = primary_hashtags
        
        description = generate_description_from_txt(file_path)
        
        sched_time = scheduled_times[i]
        scheduled_timestamp = int(sched_time.timestamp())
        
        try:
            with open(file_path, 'rb') as video_file:
                files = {
                    'source': (os.path.basename(file_path), video_file, 'video/mp4')
                }
                data = {
                    'access_token': access_token,
                    'title': title,
                    'description': description,
                    'published': str(published).lower(),
                    'scheduled_publish_time': scheduled_timestamp
                }
                
                if primary_hashtags_for_video:
                    data['primary_hashtags'] = primary_hashtags_for_video
                
                response = requests.post(url, files=files, data=data, timeout=300)
                response.raise_for_status()
                
                result = response.json()
                video_id = result.get('id')
                
                if video_id:
                    # Guardar en historial
                    save_upload_to_history(file_path, title, video_id, sched_time.isoformat(), "scheduled" if not published else "published")
                    
                    results.append({
                        "video_path": file_path,
                        "title": title,
                        "video_id": video_id,
                        "scheduled_time": sched_time.isoformat(),
                        "status": "scheduled" if not published else "published",
                        "video_url": f"https://www.facebook.com/facebook/videos/{video_id}/"
                    })
                else:
                    errors.append({"video": file_path, "error": "No se recibió video_id"})
        
        except Exception as e:
            errors.append({"video": file_path, "error": str(e)})
    
    return {
        "total_videos": len(video_paths),
        "successful": len(results),
        "failed": len(errors),
        "skipped_duplicates": len(skipped),
        "results": results,
        "errors": errors,
        "skipped": skipped,
        "start_time": scheduled_times[0].isoformat() if scheduled_times else None,
        "end_time": scheduled_times[-1].isoformat() if scheduled_times else None,
        "status": "completed_with_duplicates" if skipped else ("completed_with_errors" if errors else "success")
    }


@mcp.tool()
async def facebook_schedule_all_videos_from_folder(
    folder_path: str,
    primary_hashtags: str = "",
    gap_hours: float = 2.0,
    published: bool = False
) -> dict:
    """
    Escanea automáticamente una carpeta y sube todos los videos no subidos,
    distribuyéndolos en bloques de 5 por día en los horarios disponibles.
    
    Args:
        folder_path: Ruta a la carpeta que contiene las carpetas de videos.
        primary_hashtags: Hashtags separados por coma. Si no se proporcionan, se generan automáticamente.
        gap_hours: Horas mínimo entre cada video (por defecto: 2 horas).
        published: Si es True, publica todos inmediatamente. Si es False, programa los videos.
    
    Returns:
        Dict con el resultado completo de la distribución y subida de videos.
    """
    # Escanear carpeta para encontrar todos los videos
    folder = Path(folder_path)
    if not folder.exists():
        return {"error": f"La carpeta no existe: {folder_path}", "status": "failed"}
    
    # Encontrar todas las carpetas de videos
    video_folders = [d for d in folder.iterdir() if d.is_dir()]
    
    # Encontrar todos los videos .mp4 en cada carpeta
    all_videos = []
    for video_folder in video_folders:
        video_files = list(video_folder.glob("*.mp4")) + list(video_folder.glob("*.mov")) + list(video_folder.glob("*.avi"))
        for video_file in video_files:
            all_videos.append(str(video_file))
    
    if not all_videos:
        return {"error": "No se encontraron videos en la carpeta", "status": "failed"}
    
    # Obtener videos ya programados en Facebook
    scheduled_videos = get_scheduled_videos()
    now = datetime.now(timezone.utc)
    
    # Filtrar videos que ya fueron subidos (por hash o ruta)
    videos_to_upload = []
    already_uploaded = []
    
    for video_path in all_videos:
        check = is_video_already_uploaded(video_path)
        if check["already_uploaded"]:
            already_uploaded.append({
                "file_path": video_path,
                "title": check["title"],
                "upload_date": check["upload_date"],
                "scheduled_time": check["scheduled_time"]
            })
        else:
            videos_to_upload.append(video_path)
    
    if not videos_to_upload:
        return {
            "total_videos_found": len(all_videos),
            "already_uploaded": len(already_uploaded),
            "to_upload": 0,
            "message": "Todos los videos ya fueron subidos anteriormente",
            "status": "success"
        }
    
    # Calcular slots disponibles comenzando desde mañana
    scheduled_times = []
    current_day = now.replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)
    
    # Distribuir videos en bloques de 5 por día
    videos_per_day = 5
    for day_offset in range(10):  # Máximo 10 días de planificación
        day_videos = []
        scheduled_hours = [10, 14, 16, 18, 20]  # 10AM, 2PM, 4PM, 6PM, 8PM
        
        for i, hour in enumerate(scheduled_hours):
            if len(videos_to_upload) > 0:
                video_path = videos_to_upload.pop(0)
                day_videos.append((video_path, current_day.replace(hour=hour)))
        
        scheduled_times.extend(day_videos)
        current_day += timedelta(days=1)
        
        if not videos_to_upload:
            break
    
    # Subir videos
    access_token = get_access_token()
    url = f"{BASE_URL}/videos"
    
    results = []
    errors = []
    
    for video_path, sched_time in scheduled_times:
        title = generate_title_from_path(video_path)
        
        if not primary_hashtags:
            primary_hashtags_for_video = generate_hashtags_from_title(title)
        else:
            primary_hashtags_for_video = primary_hashtags
        
        description = generate_description_from_txt(video_path)
        scheduled_timestamp = int(sched_time.timestamp())
        
        try:
            with open(video_path, 'rb') as video_file:
                files = {
                    'source': (os.path.basename(video_path), video_file, 'video/mp4')
                }
                data = {
                    'access_token': access_token,
                    'title': title,
                    'description': description,
                    'published': str(published).lower(),
                    'scheduled_publish_time': scheduled_timestamp
                }
                
                if primary_hashtags_for_video:
                    data['primary_hashtags'] = primary_hashtags_for_video
                
                response = requests.post(url, files=files, data=data, timeout=300)
                response.raise_for_status()
                
                result = response.json()
                video_id = result.get('id')
                
                if video_id:
                    save_upload_to_history(video_path, title, video_id, sched_time.isoformat(), "scheduled" if not published else "published")
                    
                    results.append({
                        "video_path": video_path,
                        "title": title,
                        "video_id": video_id,
                        "scheduled_time": sched_time.strftime('%Y-%m-%d %H:%M UTC'),
                        "status": "scheduled" if not published else "published",
                        "video_url": f"https://www.facebook.com/facebook/videos/{video_id}/"
                    })
                else:
                    errors.append({"video": video_path, "error": "No se recibió video_id"})
        
        except Exception as e:
            errors.append({"video": video_path, "error": str(e)})
    
    return {
        "total_videos_found": len(all_videos),
        "already_uploaded": len(already_uploaded),
        "to_upload": len(videos_to_upload) + len(results) + len(errors),
        "successful": len(results),
        "failed": len(errors),
        "days_planned": len(set(r['scheduled_time'].split()[0] for r in results)) if results else 0,
        "results": results,
        "errors": errors,
        "already_uploaded_list": already_uploaded,
        "status": "completed_with_errors" if errors else ("success" if results else "failed")
    }


if __name__ == "__main__":
    mcp.run()
