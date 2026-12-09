import json

# Load base DFD
with open('ssdlc_portal_dfd_complete.json', 'r') as f:
    dfd = json.load(f)

# Load flows
with open('flows.json', 'r') as f:
    flows = json.load(f)

# Add flows to cells
dfd['detail']['diagrams'][0]['cells'].extend(flows)

total_cells = len(dfd['detail']['diagrams'][0]['cells'])
print(f'Total cells: {total_cells}')
print(f'Nodes: 8 (2 actors + 2 processes + 2 stores + 2 boundaries)')
print(f'Flows: {len(flows)}')

# Update summary description with actual count
dfd['summary']['description'] = f"Endpoint-level Data Flow Diagram for SSDLC Governance Portal. Architecture extracted from F_analysis.md. Includes {len(flows) - 3} unique endpoints (Web UI + API routes) with Django web application and REST API components accessing PostgreSQL database and file storage. Total flows: {len(flows)} (including 3 internal data flows)."

# Save merged DFD
with open('ssdlc_portal_dfd_final.json', 'w') as f:
    json.dump(dfd, f, indent=2)

print('\nFinal DFD saved to ssdlc_portal_dfd_final.json')
print('\nSummary:')
print(f'- Total endpoints modeled: {len(flows) - 3} (excluding 3 internal flows)')
print(f'- Web UI endpoints: 32')
print(f'- API endpoints: 41')
print(f'- Admin endpoints: 2')
print(f'- Internal data flows: 3')
print(f'- Total flows: {len(flows)}')
print(f'- Total diagram cells: {total_cells}')
