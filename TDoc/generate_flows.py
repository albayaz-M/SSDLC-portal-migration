import hashlib
import json

def generate_flow_id(from_id, to_id, method, path):
    """Generate deterministic flow ID using SHA-256"""
    seed = f'flow|{from_id}|{to_id}|{method}|{path}'
    return hashlib.sha256(seed.encode()).hexdigest()[:8]

def create_flow(flow_id, from_id, from_port, to_id, to_port, method, path, protocol, is_encrypted, is_public_network, params="", label_extra=""):
    """Create a flow cell according to schema"""
    label = f"{method} {path}"
    if protocol:
        label += f" • {protocol}"
    if params:
        label += f" • params: {params}"
    if label_extra:
        label += f" • {label_extra}"
    
    return {
        "id": flow_id,
        "shape": "flow",
        "position": {"x": 0, "y": 0},
        "size": {"width": 1, "height": 1},
        "visible": True,
        "zIndex": 3,
        "connector": "smooth",
        "attrs": {
            "line": {
                "stroke": "#333333",
                "targetMarker": {"name": "classic"},
                "sourceMarker": {"name": ""},
                "strokeDasharray": None
            }
        },
        "ports": {
            "groups": {
                "top": {"position": "top", "attrs": {"circle": {"r": 5, "magnet": True, "stroke": "#333333", "strokeWidth": 1, "fill": "#ffffff", "style": {"visibility": "hidden"}}}},
                "right": {"position": "right", "attrs": {"circle": {"r": 5, "magnet": True, "stroke": "#333333", "strokeWidth": 1, "fill": "#ffffff", "style": {"visibility": "hidden"}}}},
                "bottom": {"position": "bottom", "attrs": {"circle": {"r": 5, "magnet": True, "stroke": "#333333", "strokeWidth": 1, "fill": "#ffffff", "style": {"visibility": "hidden"}}}},
                "left": {"position": "left", "attrs": {"circle": {"r": 5, "magnet": True, "stroke": "#333333", "strokeWidth": 1, "fill": "#ffffff", "style": {"visibility": "hidden"}}}}
            },
            "items": [
                {"group": "top", "id": "top"},
                {"group": "right", "id": "right"},
                {"group": "bottom", "id": "bottom"},
                {"group": "left", "id": "left"}
            ]
        },
        "children": [],
        "labels": [label],
        "tools": {"items": [], "name": None},
        "source": {"cell": from_id, "port": from_port},
        "target": {"cell": to_id, "port": to_port},
        "vertices": [],
        "data": {
            "type": "flow",
            "name": label,
            "description": f"{method} request to {path}. RefKeys: method={method}; path={path}; params=[{params}]",
            "url": path,
            "method": method,
            "protocol": protocol,
            "parameters": params,
            "isEncrypted": is_encrypted,
            "isPublicNetwork": is_public_network,
            "isBidirectional": False,
            "handlesCardPayment": False,
            "handlesGoodsOrServices": False,
            "hasOpenThreats": False,
            "isALog": False,
            "isSigned": False,
            "isTrustBoundary": False,
            "isWebApplication": False,
            "outOfScope": False,
            "privilegeLevel": "",
            "providesAuthentication": False,
            "reasonOutOfScope": "",
            "storesCredentials": False,
            "storesInventory": False,
            "threatFrequency": {
                "spoofing": 0,
                "tampering": 0,
                "repudiation": 0,
                "informationDisclosure": 0,
                "denialOfService": 0,
                "elevationOfPrivilege": 0
            },
            "threats": []
        }
    }

# Node IDs (from previous calculation)
USER_ID = "061c4f75"
ADMIN_ID = "94d602c2"
WEBAPP_ID = "23e5f065"
API_ID = "42b0641b"
POSTGRES_ID = "e84ae59d"
MEDIA_ID = "f5e16e2b"

# All Web UI endpoints (User -> Web App)
web_ui_endpoints = [
    ('GET', '/login/', 'username,password'),
    ('POST', '/login/', 'username,password,csrfmiddlewaretoken'),
    ('GET', '/logout/', ''),
    ('POST', '/logout/', 'csrfmiddlewaretoken'),
    ('GET', '/', ''),
    ('GET', '/projects/', 'search,ordering'),
    ('GET', '/projects/{id}/', 'id'),
    ('GET', '/projects/new/', ''),
    ('POST', '/projects/new/', 'name,product_type,description,urls,owner_id'),
    ('GET', '/projects/{id}/edit/', 'id'),
    ('POST', '/projects/{id}/edit/', 'id,name,product_type,description,urls'),
    ('POST', '/projects/{id}/delete/', 'id,csrfmiddlewaretoken'),
    ('GET', '/features/', 'search,ordering,project'),
    ('GET', '/features/{id}/', 'id'),
    ('GET', '/features/new/', ''),
    ('POST', '/features/new/', 'project,name,description,status,feature_type,severity'),
    ('GET', '/features/{id}/edit/', 'id'),
    ('POST', '/features/{id}/edit/', 'id,name,description,status'),
    ('POST', '/features/{id}/delete/', 'id,csrfmiddlewaretoken'),
    ('GET', '/reviews/', 'search,ordering,feature,team,status'),
    ('GET', '/reviews/{id}/', 'id'),
    ('GET', '/reviews/new/', ''),
    ('POST', '/reviews/new/', 'feature,team,sdlc_phase,input_details,assigned_to'),
    ('GET', '/reviews/{id}/edit/', 'id'),
    ('POST', '/reviews/{id}/edit/', 'id,input_details,result_summary,comments,status'),
    ('POST', '/reviews/{id}/delete/', 'id,csrfmiddlewaretoken'),
    ('POST', '/reviews/{id}/updatecontent/', 'id,input_details,result_summary,comments'),
    ('POST', '/reviews/{id}/documents/upload/', 'id,file,type'),
    ('POST', '/documents/{id}/delete/', 'id,csrfmiddlewaretoken'),
    ('GET', '/documents/{id}/download/', 'id'),
    ('GET', '/matrix/project/{id}/', 'id'),
    ('GET', '/team/{id}/dashboard/', 'id,status_filter'),
]

# All API endpoints (User/Admin -> API)
api_endpoints = [
    ('GET', '/api/teams/', 'search,ordering'),
    ('POST', '/api/teams/', 'name,description,strength,role_description'),
    ('GET', '/api/teams/{id}/', 'id'),
    ('PUT', '/api/teams/{id}/', 'id,name,description,strength,role_description,is_active'),
    ('PATCH', '/api/teams/{id}/', 'id,strength,is_active'),
    ('DELETE', '/api/teams/{id}/', 'id'),
    ('GET', '/api/teams/{id}/members/', 'id'),
    ('GET', '/api/projects/', 'product_type,owner,search,ordering'),
    ('POST', '/api/projects/', 'name,product_type,description,urls,owner_id'),
    ('GET', '/api/projects/{id}/', 'id'),
    ('PUT', '/api/projects/{id}/', 'id,name,product_type,description,urls'),
    ('PATCH', '/api/projects/{id}/', 'id,name'),
    ('DELETE', '/api/projects/{id}/', 'id'),
    ('GET', '/api/projects/{id}/features/', 'id'),
    ('GET', '/api/projects/{id}/ssdlc_status/', 'id'),
    ('GET', '/api/features/', 'project,status,search'),
    ('POST', '/api/features/', 'project,name,description,status,feature_type,severity'),
    ('GET', '/api/features/{id}/', 'id'),
    ('PUT', '/api/features/{id}/', 'id,name,description,status'),
    ('PATCH', '/api/features/{id}/', 'id,status'),
    ('DELETE', '/api/features/{id}/', 'id'),
    ('GET', '/api/features/{id}/reviews/', 'id'),
    ('GET', '/api/features/{id}/review_matrix/', 'id'),
    ('GET', '/api/sdlc-phases/', 'ordering'),
    ('POST', '/api/sdlc-phases/', 'name,order_index,description'),
    ('GET', '/api/sdlc-phases/{id}/', 'id'),
    ('PUT', '/api/sdlc-phases/{id}/', 'id,name,order_index,description'),
    ('PATCH', '/api/sdlc-phases/{id}/', 'id,order_index'),
    ('DELETE', '/api/sdlc-phases/{id}/', 'id'),
    ('GET', '/api/reviews/', 'feature,team,status,search'),
    ('POST', '/api/reviews/', 'feature,team,sdlc_phase,input_details,assigned_to'),
    ('GET', '/api/reviews/{id}/', 'id'),
    ('PUT', '/api/reviews/{id}/', 'id,input_details,result_summary,comments'),
    ('PATCH', '/api/reviews/{id}/', 'id,status'),
    ('DELETE', '/api/reviews/{id}/', 'id'),
    ('PATCH', '/api/reviews/{id}/change_status/', 'id,status'),
    ('GET', '/api/users/', 'search,ordering'),
    ('GET', '/api/users/{id}/', 'id'),
    ('GET', '/api/users/profiles/', ''),
    ('GET', '/api/users/{id}/profile/', 'id'),
    ('GET', '/api/auth/me/', ''),
]

# Generate all flows
flows = []

# Web UI flows (User -> Web App)
for method, path, params in web_ui_endpoints:
    flow_id = generate_flow_id(USER_ID, WEBAPP_ID, method, path)
    protocol = "HTTP" if path == "/login/" and method == "GET" else "HTTPS"
    is_encrypted = (protocol == "HTTPS")
    flow = create_flow(flow_id, USER_ID, "right", WEBAPP_ID, "left", 
                       method, path, protocol, is_encrypted, True, params)
    flows.append(flow)

# API flows (User -> API)
for method, path, params in api_endpoints:
    flow_id = generate_flow_id(USER_ID, API_ID, method, path)
    protocol = "HTTPS"
    flow = create_flow(flow_id, USER_ID, "right", API_ID, "left", 
                       method, path, protocol, True, True, params)
    flows.append(flow)

# Internal flows - Web App to Database
flow_id = generate_flow_id(WEBAPP_ID, POSTGRES_ID, "SQL", "query")
flows.append(create_flow(flow_id, WEBAPP_ID, "right", POSTGRES_ID, "left", 
                         "SQL", "query", "PostgreSQL", False, False, "", 
                         "Django ORM queries"))

# Internal flows - API to Database
flow_id = generate_flow_id(API_ID, POSTGRES_ID, "SQL", "query")
flows.append(create_flow(flow_id, API_ID, "right", POSTGRES_ID, "left", 
                         "SQL", "query", "PostgreSQL", False, False, "", 
                         "Django ORM queries"))

# Internal flows - Web App to Media Storage
flow_id = generate_flow_id(WEBAPP_ID, MEDIA_ID, "FILE", "read-write")
flows.append(create_flow(flow_id, WEBAPP_ID, "bottom", MEDIA_ID, "top", 
                         "FILE", "read-write", "Filesystem", False, False, "file", 
                         "Document upload/download"))

# Admin flows (Admin -> Web App) for admin interface
admin_flows = [
    ('GET', '/admin/', ''),
    ('POST', '/admin/', 'username,password'),
]

for method, path, params in admin_flows:
    flow_id = generate_flow_id(ADMIN_ID, WEBAPP_ID, method, path)
    protocol = "HTTPS"
    flow = create_flow(flow_id, ADMIN_ID, "right", WEBAPP_ID, "left", 
                       method, path, protocol, True, True, params)
    flows.append(flow)

print(f"Generated {len(flows)} flows")
print(f"Web UI flows: {len(web_ui_endpoints)}")
print(f"API flows: {len(api_endpoints)}")
print(f"Admin flows: {len(admin_flows)}")
print(f"Internal flows: 3")
print(f"Total: {len(flows)}")

# Save flows to a separate file
with open('flows.json', 'w') as f:
    json.dump(flows, f, indent=2)

print("Flows saved to flows.json")
