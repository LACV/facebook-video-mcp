# MCP Server - Facebook Video Upload

Servidor MCP para subir y programar videos automáticamente en la página "Pipo Reflexiona" de Facebook.

## 📁 Estructura del Proyecto

```
/home/sistemas/Dev/mcp-servers/facebook-video-upload/
├── .env                          # Credenciales (NO compartir)
├── .env.example                  # Plantilla del .env
├── requirements.txt              # Dependencias Python
├── upload_history.json           # Historial de subidas (auto-generado)
├── mcp_server.py                 # Servidor MCP principal
└── venv/                         # Entorno virtual Python
```

## 🚀 Instalación

```bash
cd /home/sistemas/Dev/mcp-servers/facebook-video-upload
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## ⚙️ Configuración

### Archivo `.env`

```env
FACEBOOK_PAGE_ID=1072751609253401
FACEBOOK_PAGE_TOKEN=TU_PAGE_TOKEN_AQUI
```

### Configuración en Opencode

El servidor está configurado en `/home/sistemas/.config/opencode/opencode.json`:

```json
{
  "mcp": {
    "facebook-video-upload": {
      "type": "local",
      "command": ["/home/sistemas/Dev/mcp-servers/facebook-video-upload/venv/bin/python", "/home/sistemas/Dev/mcp-servers/facebook-video-upload/mcp_server.py"],
      "environment": {
        "FACEBOOK_PAGE_ID": "1072751609253401",
        "FACEBOOK_PAGE_TOKEN": "TU_PAGE_TOKEN_AQUI"
      }
    }
  }
}
```

## 🛠️ Herramientas Disponibles

### 1. `facebook_upload_video`
Sube un video individual con metadata automática.

**Parámetros:**
- `file_path` (obligatorio): Ruta al archivo de video
- `title`: Título del video (auto-generado si no se proporciona)
- `description`: Descripción (se lee del .txt o se genera automáticamente)
- `primary_hashtags`: Hashtags (auto-generados si no se proporcionan)
- `scheduled_publish_time`: Fecha/hora en formato ISO 8601
- `published`: `true` para publicar inmediatamente, `false` para programar

**Ejemplo:**
```
Sube el video /home/sistemas/Dev/MCP/alma-narradora/narraciones/El_Cuchillo_en_la_Sombra/El_Cuchillo_en_la_Sombra.mp4 a Pipo Reflexiona
```

### 2. `facebook_batch_schedule_videos`
Sube múltiples videos con distribución automática de horarios.

**Parámetros:**
- `video_paths`: Lista de rutas a los videos
- `primary_hashtags`: Hashtags (auto-generados)
- `start_time`: Fecha/hora de inicio en formato ISO 8601
- `gap_hours`: Horas entre videos (por defecto: 2)
- `published`: `true` o `false`

**Ejemplo:**
```
Sube estos 5 videos de narraciones, programa uno cada 4 horas
```

### 3. `facebook_schedule_all_videos_from_folder`
Escanea una carpeta y sube TODOS los videos no subidos, distribuyéndolos en bloques de 5 por día.

**Parámetros:**
- `folder_path`: Ruta a la carpeta con las carpetas de videos
- `primary_hashtags`: Hashtags (auto-generados)
- `gap_hours`: Horas entre videos
- `published`: `true` o `false`

**Ejemplo:**
```
Sube todos los videos de narraciones
```

### 4. `facebook_get_video_status`
Consulta el estado de subida de un video.

**Parámetros:**
- `video_id`: El ID del video

**Ejemplo:**
```
¿Cómo está el estado del video con ID 123456789?
```

### 5. `facebook_list_pages`
Lista las páginas de Facebook accesibles.

**Ejemplo:**
```
¿Qué páginas tengo disponibles?
```

### 6. `facebook_list_scheduled_videos`
Lista los videos programados y publicados.

**Ejemplo:**
```
¿Qué videos tengo ya programados?
```

### 7. `facebook_check_duplicates`
Verifica cuáles videos ya fueron subidos.

**Parámetros:**
- `video_paths`: Lista de rutas a los videos

**Ejemplo:**
```
Verifica si estos videos ya fueron subidos
```

### 8. `facebook_get_upload_history`
Muestra el historial completo de subidas.

**Ejemplo:**
```
¿Qué videos he subido a Facebook?
```

## 📅 Horarios Automáticos

Por defecto, los videos se programan en estos horarios:

| Video | Hora |
|-------|------|
| 1 | 10:00 AM |
| 2 | 2:00 PM |
| 3 | 4:00 PM |
| 4 | 6:00 PM |
| 5 | 8:00 PM |

## 📝 Generación Automática de Metadata

### Títulos
Se generan automáticamente desde el nombre del archivo:
- `El_Cuchillo_en_la_Sombra.mp4` → "El Cuchillo En La Sombra"

### Descripciones
1. Busca el archivo `.txt` junto al video
2. Extrae las 2-3 primeras oraciones (máx. 280 caracteres)
3. Si no existe `.txt`, genera: "Escucha esta reflexión: {título}. Una historia que te hará pensar."

### Hashtags
Se generan automáticamente desde el título:
- `El Cuchillo en la Sombra` → `#Cuchillo,#Sombra,reflexión,historia,pensamiento`

## 📊 Control de Duplicados

El sistema guarda un historial en `upload_history.json` con:
- Ruta del archivo
- Hash del archivo
- Fecha de subida
- Fecha de programación
- ID del video en Facebook

Si intentas subir un video ya subido, el sistema lo detecta y lo salta.

## 🎯 Comandos de Uso

### Subir un video individual
```
Sube /home/sistemas/Dev/MCP/alma-narradora/narraciones/El_Cuchillo_en_la_Sombra/El_Cuchillo_en_la_Sombra.mp4 a Pipo Reflexiona
```

### Subir múltiples videos
```
Sube 3 videos de narraciones, programa uno cada 3 horas
```

### Subir todos los videos (recomendado)
```
Sube todos los videos de narraciones
```

### Verificar duplicados
```
Verifica si estos videos ya fueron subidos
```

### Ver historial
```
¿Qué videos he subido a Facebook?
```

### Ver videos programados
```
¿Qué videos tengo ya programados?
```

## 🔧 Mantenimiento

### Rotar Token de Facebook
Los tokens expiran en 60 días. Para renovar:
1. Ir a [Facebook Developer Portal](https://developers.facebook.com/tools/explorer/)
2. Seleccionar app "Alma Narradora"
3. Generar nuevo Page Access Token
4. Actualizar `.env` y `opencode.json`

### Verificar estado de videos
```
Consulta el estado del video 123456789
```

### Limpiar historial
Eliminar `upload_history.json` y reiniciar el servidor.

## ⚠️ Limitaciones

- Formato de video: mp4, mov, avi, wmv, flv, mkv, webm
- Tamaño máximo: 4 GB
- Duración máxima: 240 minutos (4 horas)
- Los videos se suben a la página "Pipo Reflexiona" (ID: 1072751609253401)

## 🔗 Enlaces Útiles

- [Facebook Developer Portal](https://developers.facebook.com/)
- [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
- [Documentación MCP](https://modelcontextprotocol.io/)
