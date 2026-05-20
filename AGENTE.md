# Video Publisher Agent

Agente automatizado para publicar videos en la página "Pipo Reflexiona" de Facebook.

## 🎯 Función

Este agente se encarga automáticamente de:
1. Escanear la carpeta de videos de narraciones
2. Verificar cuáles videos ya fueron subidos
3. Subir los videos restantes con distribución inteligente de horarios
4. Generar títulos, descripciones y hashtags automáticamente
5. Programar 5 videos por día en horarios óptimos (10AM, 2PM, 4PM, 6PM, 8PM)

## 📁 Ubicación de Videos

```
/home/sistemas/Dev/MCP/alma-narradora/narraciones/
```

Cada video está en una carpeta con su título:
```
narraciones/
├── El_Cuchillo_en_la_Sombra/
│   ├── El_Cuchillo_en_la_Sombra.mp4
│   └── El_Cuchillo_en_la_Sombra.txt
├── El_Silencio_Más_Profundo/
│   ├── El_Silencio_Más_Profundo.mp4
│   └── El_Silencio_Más_Profundo.txt
└── ...
```

## 🚀 Cómo Usar

### Opción 1: Comando Directo (Recomendado)

Simplemente dile al agente:

```
Sube todos los videos de narraciones
```

O:

```
Publica todos los videos disponibles en Pipo Reflexiona
```

El agente automáticamente:
- Escanea la carpeta
- Verifica duplicados
- Sube los videos con distribución de 5 por día
- Muestra el resultado

### Opción 2: Subida Individual

```
Sube El_Cuchillo_en_la_Sombra.mp4 a Pipo Reflexiona
```

### Opción 3: Subida Parcial

```
Sube 3 videos de narraciones, programa uno cada 4 horas
```

## 📅 Programación Automática

El agente distribuye los videos así:

| Día | Horarios | Cantidad |
|-----|----------|----------|
| Día 1 | 10AM, 2PM, 4PM, 6PM, 8PM | 5 videos |
| Día 2 | 10AM, 2PM, 4PM, 6PM, 8PM | 5 videos |
| Día 3 | 10AM, 2PM, 4PM, 6PM, 8PM | 5 videos |
| ... | ... | ... |

## 📊 Estado del Proceso

Para ver el progreso:

```
¿Qué videos tengo ya programados?
¿Cuántos videos me quedan por subir?
¿Cuál es el estado de subida?
```

## 🔄 Flujo de Trabajo

1. **Escaneo**: El agente busca todos los `.mp4` en `/home/sistemas/Dev/MCP/alma-narradora/narraciones/`
2. **Filtrado**: Verifica cuáles ya fueron subidos usando `upload_history.json`
3. **Distribución**: Asigna 5 videos por día en los horarios óptimos
4. **Subida**: Usa el MCP server para subir cada video con:
   - Título automático desde el nombre del archivo
   - Descripción resumida del archivo `.txt` (2-3 oraciones)
   - Hashtags automáticos generados desde el título
5. **Registro**: Guarda el historial en `upload_history.json`

## ⚙️ Configuración del Agente

El agente usa el MCP Server configurado en:
```
/home/sistemas/.config/opencode/opencode.json
```

Herramienta: `facebook-video-upload`

## 📋 Ejemplos de Uso

### Subir todos los videos
```
Sube todos los videos de narraciones
```

### Subir solo los videos de hoy
```
Programa 5 videos para hoy empezando a las 10AM
```

### Verificar estado
```
¿Cuántos videos tengo programados para esta semana?
```

### Ver historial completo
```
¿Qué videos he subido a Facebook?
```

## 🎨 Metadata Automática

### Títulos
- Se generan desde el nombre del archivo
- Ejemplo: `El_Cuchillo_en_la_Sombra.mp4` → "El Cuchillo En La Sombra"

### Descripciones
- Lee el archivo `.txt` junto al video
- Extrae las 2-3 primeras oraciones significativas
- Máximo 280 caracteres

### Hashtags
- Generados automáticamente desde el título
- Incluye tags comunes del nicho
- Ejemplo: `#Cuchillo,#Sombra,reflexión,historia,pensamiento`

## ⚠️ Notas Importantes

1. **Tokens**: Los tokens de Facebook expiran en 60 días
2. **Duplicados**: El sistema detecta automáticamente videos ya subidos
3. **Horarios**: Los videos se programan en bloques de 5 por día
4. **Formatos**: Solo acepta mp4, mov, avi, wmv, flv, mkv, webm
5. **Tamaño**: Máximo 4 GB por video

## 🔧 Troubleshooting

### Error de conexión
Verifica que el MCP server esté corriendo:
```bash
cd /home/sistemas/Dev/mcp-servers/facebook-video-upload
source venv/bin/activate
python mcp_server.py
```

### Token expirado
Genera un nuevo token en [Facebook Developer Portal](https://developers.facebook.com/tools/explorer/)

### Video no subido
Verifica el historial:
```
¿Cuál es el estado del video con ID [video_id]?
```
