# Arquitectura de Microservicios Segura, Observable y Tolerante a Fallos en Kubernetes

Documentación técnica del sistema distribuido basado en **Python (Flask)**, **Docker**, **Kubernetes**, **Nginx TLS**, **Prometheus**, **Grafana** y **GitHub Actions**.

Sistema distribuido basado en microservicios desarrollados con Python (Flask), contenerizados con Docker y orquestados en Kubernetes (Docker Desktop). La solución integra cifrado de extremo a extremo mediante un gateway Nginx con TLS/HTTPS, autenticación basada en JWT con control de acceso por roles, escalado automático horizontal (HPA), autorrecuperación (self-healing), observabilidad en tiempo real con Prometheus y Grafana, y un flujo de integración y entrega continua (CI/CD) con GitHub Actions.

## Tabla de contenido

1. [Estructura del proyecto](#1-estructura-del-proyecto)
2. [Arquitectura y funcionamiento general](#2-arquitectura-y-funcionamiento-general)
3. [Pilares técnicos implementados](#3-pilares-técnicos-implementados)
4. [Guía de despliegue y ejecución local](#4-guía-de-despliegue-y-ejecución-local)
5. [Resumen de pruebas y evidencias verificadas](#5-resumen-de-pruebas-y-evidencias-verificadas)

---

## 1. Estructura del proyecto

```text
ProyectoMicroservicios/
├── .github/
│   └── workflows/
│       └── ci-cd.yml        # Pipeline automatizado de CI/CD en GitHub Actions
├── auth-service/            # Microservicio de autenticación y emisión de tokens JWT
│   ├── Dockerfile
│   ├── app.py
│   └── requirements.txt
├── catalog-service/         # Microservicio de catálogo protegido con métricas Prometheus (v2)
│   ├── Dockerfile
│   ├── app.py
│   └── requirements.txt
├── frontend/                # Interfaz web cliente y puerta de consumo interno
│   ├── Dockerfile
│   ├── app.py
│   └── requirements.txt
├── k8s/                     # Manifiestos declarativos de Kubernetes
│   │                        # (Deployments, Services, HPA, Secrets, ConfigMaps)
│   └── tls-gateway.yaml     # Proxy inverso Nginx con cifrado TLS 1.2 / 1.3
└── .gitignore               # Exclusión de llaves privadas (tls.key, tls.crt) y cachés de Python
```
![Estructura](https://github.com/Straiandl/Proyecto-microservicios/blob/deb3ef6c0e23a7857c88d12fb754f37ac736d888/Captura%20de%20pantalla%202026-11-29%20122701.png)
---

## 2. Arquitectura y funcionamiento general
![interfaz](https://github.com/Straiandl/Proyecto-microservicios/blob/e107d7ca5919cc883ec17dd485c83de2d39d3311/Captura%20de%20pantalla%202026-11-29%20113827.png)

El sistema desacopla la interfaz de usuario, la gestión de identidades, la lógica de negocio y la observabilidad en contenedores independientes comunicados a través de la red interna de Kubernetes (`ClusterIP`).

| Componente | Tecnología / Imagen | Puerto interno | Réplicas | Función principal |
|---|---|---|---|---|
| `tls-gateway` | `nginx:1.27-alpine` | 443 | 1 | Punto de entrada HTTPS; termina el cifrado TLS 1.2/1.3 y redirige tráfico al `frontend`. |
| `frontend` | Python 3.11 / Flask | 8080 | 2 | Interfaz web para iniciar sesión, consultar el catálogo, agregar recursos y visualizar el pod que atiende la petición. |
| `auth-service` | Python 3.11 / Flask | 5001 | 1 | Valida credenciales y genera tokens JWT firmados con el rol del usuario (`admin` o `invitado`). |
| `catalog-service` | Python 3.11 / Flask (v2) | 5002 | 2 (escalable vía HPA) | Administra los recursos del catálogo, verifica JWT y permisos por rol, y expone `/health` y `/metrics`. |
| `prometheus` | Prometheus | 9090 | 1 | Recolecta métricas cada 5 segundos desde `catalog-service:5002/metrics`. |
| `grafana` | Grafana | 3000 | 1 | Panel de visualización conectado a `http://prometheus:9090` para graficar tráfico y errores de autorización. |



### Flujo de una petición paso a paso

1. **Entrada cifrada:** el cliente accede mediante el navegador a `https://localhost:8443` (túnel hacia el puerto 443 de `tls-gateway`). Nginx negocia la conexión segura con TLS 1.2/1.3 usando el certificado almacenado en el Secret de Kubernetes y reenvía la petición hacia `http://frontend:8080`.
2. **Autenticación:** cuando el usuario inicia sesión desde el `frontend`, este envía las credenciales a `auth-service`, el cual valida el usuario y responde con un token JWT firmado con la clave secreta compartida (`app-secrets`).
3. **Autorización y balanceo interno:** al consultar o intentar crear recursos en el catálogo, el `frontend` adjunta el JWT en la petición hacia el servicio `catalog-service`. Kubernetes distribuye la carga entre las réplicas activas disponibles.
4. **Validación de permisos y registro de métricas:** el pod de `catalog-service` verifica la firma del JWT y el rol del usuario. Si es una consulta válida o una escritura realizada por `admin`, procesa la operación e incrementa el contador `catalog_requests_total`. Si un usuario sin privilegios (como `invitado`) intenta crear un recurso, rechaza la solicitud e incrementa el contador de seguridad `catalog_auth_errors_total`.
5. **Recolección y visualización:** Prometheus consulta periódicamente `/metrics` en `catalog-service:5002` y almacena las series de tiempo, las cuales se grafican en tiempo real dentro de Grafana.

---

## 3. Pilares técnicos implementados

### Seguridad y cifrado

- **Cifrado en tránsito (TLS/HTTPS):** el servicio `tls-gateway` monta un certificado X.509 autofirmado (RSA de 2048 bits, `CN=localhost`, `O=ProyectoMicroservicios`) inyectado de forma segura como volumen de solo lectura desde el recurso Secret llamado `app-tls-secret`.
- **Autenticación y control de acceso (JWT + RBAC):** la comunicación hacia el catálogo exige un token JWT válido. Las acciones de escritura están restringidas al rol `admin`, bloqueando intentos no autorizados del perfil `invitado`.
- **Gestión de secretos y protección del repositorio:** las credenciales sensibles se administran mediante Kubernetes Secrets (`app-secrets` y `app-tls-secret`), mientras que `.gitignore` impide que las llaves privadas (`tls.key`, `tls.crt`) se suban al repositorio en GitHub.

### Resiliencia, tolerancia a fallos y escalado

- **Autorrecuperación (self-healing):** los Deployments supervisan continuamente el estado de cada pod mediante el endpoint `/health`. Ante la eliminación o caída abrupta de un pod, el controlador de Kubernetes aprovisiona un reemplazo automáticamente sin interrumpir el servicio.
- **Escalado automático horizontal (`catalog-hpa`):** un `HorizontalPodAutoscaler` monitoriza el consumo de CPU de `catalog-service` con un umbral objetivo del 50%, incrementando el número de réplicas bajo carga intensa y reduciéndolas al normalizarse el tráfico.
- **Actualizaciones sin tiempo de inactividad (Rolling Updates):** al actualizar `catalog-service` a la versión `v2`, Kubernetes levanta los nuevos pods y verifica su disponibilidad antes de terminar las réplicas anteriores, evitando cortes de servicio.
En la imagen se puede ver como todos los servicios se estan ejecutando, y funcionando
![Servicios](https://github.com/Straiandl/Proyecto-microservicios/blob/40a2d8fa6513f0502ae75813b29aacd1b4607425/Captura%20de%20pantalla%202026-11-29%20120102.png)

### Observabilidad y monitorización

- **Métricas personalizadas:** `catalog-service` instrumenta dos contadores clave expuestos en `/metrics`:
  - `catalog_requests_total`: total de peticiones atendidas por cada réplica, evidenciando también el balanceo de carga interno entre pods.
  - `catalog_auth_errors_total`: intentos bloqueados por falta de autorización o permisos insuficientes.
- **Visualización:** Prometheus realiza scraping automático cada 5 segundos según `ConfigMap/prometheus-config`, y Grafana consume esa fuente de datos para mostrar la evolución en tiempo real.
![grafica](https://github.com/Straiandl/Proyecto-microservicios/blob/3fbac3d46112e1e182c9b4d8f5d88c05ce78099c/Captura%20de%20pantalla%202026-11-29%20121834.png) 

### Automatización CI/CD con GitHub Actions

Cada `push` o `pull_request` hacia la rama `main` ejecuta automáticamente el flujo definido en `.github/workflows/ci-cd.yml`:

| Etapa (Job) | Descripción | Validación clave |
|---|---|---|
| 1. `validate` | Verifica sintaxis de Python (`py_compile`) en los tres microservicios y valida la estructura de todos los manifiestos en `k8s/*.yaml` usando `PyYAML`. | Detiene el pipeline ante cualquier error de código o YAML mal formado. |
| 2. `build-images` | Construye automáticamente las imágenes Docker de `auth-service`, `catalog-service` y `frontend` etiquetadas con el SHA del commit (`github.sha`). | Garantiza que los tres `Dockerfile` compilen sin errores en un entorno limpio. |
| 3. `deploy` | En la rama `main`, aplica los manifiestos si existe el secreto `KUBECONFIG_DATA`, o valida la preparación de los manifiestos para el clúster local de Docker Desktop. | Confirma la disponibilidad del paquete listo para despliegue continuo. |

---

## 4. Guía de despliegue y ejecución local

### Requisitos previos

- Docker Desktop con el clúster local de Kubernetes habilitado y en ejecución.
- `kubectl` configurado apuntando al contexto `docker-desktop`.
- Git (para control de versiones y sincronización con GitHub).

### Instalación desde cero

**1. Clonar el repositorio:**

```bash
git clone https://github.com/Straiandl/Proyecto-microservicios.git
cd Proyecto-microservicios
```

**2. Construir las imágenes locales de los microservicios:**

```bash
docker build -t auth-service:v1 ./auth-service
docker build -t catalog-service:v2 ./catalog-service
docker build -t frontend:v1 ./frontend
```

**3. Generar el certificado TLS autofirmado y cargarlo como Secret en Kubernetes:**

```powershell
docker run --rm -v "${PWD}:/certs" alpine/openssl req -x509 -nodes -days 365 -newkey rsa:2048 -keyout /certs/tls.key -out /certs/tls.crt -subj "/CN=localhost/O=ProyectoMicroservicios"
kubectl create secret tls app-tls-secret --cert=tls.crt --key=tls.key
```

> En Linux/macOS (bash), reemplaza `${PWD}` por `$(pwd)`.

**4. Desplegar todos los recursos en el clúster y verificar su estado:**

```bash
kubectl apply -f k8s/
kubectl get pods
```

Todos los pods (`auth-service`, `catalog-service`, `frontend`, `prometheus`, `grafana` y `tls-gateway`) deben mostrarse en estado `1/1 Running`.

### Acceso a los servicios

Abrir una terminal dedicada por cada túnel de acceso local.

**Aplicación web con HTTPS (TLS Gateway):**

```bash
kubectl port-forward service/tls-gateway 8443:443
```

Acceder en el navegador a <https://localhost:8443> y aceptar la advertencia del certificado autofirmado local.

**Panel de Grafana (observabilidad):**

```bash
kubectl port-forward service/grafana 3000:3000
```

Acceder a <http://localhost:3000> (usuario `admin`, contraseña `admin`), agregar Prometheus como *Data source* apuntando a `http://prometheus:9090` y consultar `catalog_requests_total` o `catalog_auth_errors_total` en *Explore*.

---

## 5. Resumen de pruebas y evidencias verificadas

| Prueba realizada | Mecanismo validado | Resultado observado |
|---|---|---|
| Inyección de fallos | Eliminación manual de pods activos (`kubectl delete pod`). | Kubernetes recreó automáticamente los pods manteniendo disponibilidad continua. |
| Prueba de estrés de CPU | Escalado automático mediante `catalog-hpa` (umbral 50% CPU). | Incremento dinámico de réplicas de `catalog-service` bajo alta demanda. |
| Despliegue de versión v2 | Rolling Update en `deployment/catalog-service`. | Transición progresiva de réplicas sin caída del servicio. |
| Control de acceso por roles | Intento de creación de recursos con sesión `invitado` vs. `admin`. | Bloqueo por JWT/rol y aumento inmediato en `catalog_auth_errors_total`. |
| Cifrado de tráfico | Acceso mediante `https://localhost:8443` vía `tls-gateway`. | Certificado válido de `CN=localhost` servido desde `app-tls-secret` sobre TLS 1.2/1.3. |
| Integración continua | `git push` a `main` en `Straiandl/Proyecto-microservicios`. | Los tres trabajos de GitHub Actions (`validate`, `build-images`, `deploy`) finalizaron en verde. |
