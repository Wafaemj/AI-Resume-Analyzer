import json

def update_workflow():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 1. Locate and remove old nodes
    nodes = data.get("nodes", [])
    new_nodes = []
    for node in nodes:
        if node.get("name") in ["Extract Email Metadata", "Detect Application & Filter CV"]:
            continue
        new_nodes.append(node)

    # 2. Define the new combined node
    js_code = """const items = $input.all();

return items.map(item => {
  const email = item.json || {};
  const binary = item.binary || {};

  // 1. Extract subject, body, date, sender
  const headers = email.payload?.headers || email.headers || [];
  const getHeader = (headers, name) => {
    if (!Array.isArray(headers)) return '';
    const found = headers.find(h => h && h.name && h.name.toLowerCase() === name.toLowerCase());
    return found ? found.value : '';
  };

  const subject = email.subject || getHeader(headers, 'subject') || '';
  const fromRaw = email.from || email.fromEmail || email.sender || getHeader(headers, 'from') || '';
  const date = email.date || getHeader(headers, 'date') || new Date().toISOString();

  // Parse sender name & email
  const emailRegex = /([^<]+)?<?([a-zA-Z0-9._%+\\-]+@[a-zA-Z0-9.\\-]+\\.[a-zA-Z]{2,})>?/;
  const match = fromRaw.match(emailRegex);
  const senderName = match && match[1] ? match[1].trim().replace(/\"/g, '').trim() : 'Unknown';
  const senderEmail = match && match[2] ? match[2].trim() : (fromRaw || 'unknown@email.com');

  // Extract body
  let body = email.text || email.body || email.snippet || email.textPlain || '';
  if (!body && email.payload) {
    if (email.payload.body?.data) {
      body = email.payload.body.data;
    } else if (Array.isArray(email.payload.parts)) {
      const plainPart = email.payload.parts.find(p => p.mimeType === 'text/plain');
      if (plainPart && plainPart.body?.data) {
        body = plainPart.body.data;
      }
    }
  }

  // 2. Filter keywords
  const keywords = [
    "cv", "resume", "curriculum vitae", "candidature", "stage", "pfe", 
    "internship", "job application", "demande de stage", "recrutement", "application", "poste"
  ];
  const subjectLower = subject.toLowerCase();
  const bodyLower = body.toLowerCase();
  const hasKeyword = keywords.some(keyword => subjectLower.includes(keyword) || bodyLower.includes(keyword));

  // 3. Find attachments (JSON and Binary)
  const allowedExtensions = [".pdf", ".doc", ".docx", ".png", ".jpg", ".jpeg"];
  const excludeKeywords = ["facture", "invoice", "logo", "banner", "signature", "publicite", "advertisement", "receipt", "contract", "devis"];
  
  let detectedFiles = [];

  // Extract from JSON parts recursively
  const extractParts = (parts) => {
    let list = [];
    if (!Array.isArray(parts)) return list;
    for (const part of parts) {
      if (part.filename) {
        list.push({ filename: part.filename, mimeType: part.mimeType || '', attachmentId: part.body?.attachmentId || null });
      }
      if (part.parts) {
        list = list.concat(extractParts(part.parts));
      }
    }
    return list;
  };
  
  let jsonAttachments = [];
  if (Array.isArray(email.attachments)) jsonAttachments = jsonAttachments.concat(email.attachments);
  if (Array.isArray(email.attachment)) jsonAttachments = jsonAttachments.concat(email.attachment);
  if (email.payload && Array.isArray(email.payload.parts)) jsonAttachments = jsonAttachments.concat(extractParts(email.payload.parts));

  for (const a of jsonAttachments) {
    const name = a.filename || a.fileName || a.name || a.binary_key || "";
    if (name) {
      detectedFiles.push({ name: name, binary_key: a.binary_key || null });
    }
  }

  // Extract from n8n binary keys
  const binaryKeys = Object.keys(binary);
  for (const key of binaryKeys) {
    const fileName = binary[key]?.fileName || key;
    if (!detectedFiles.some(f => f.name === fileName)) {
      detectedFiles.push({ name: fileName, binary_key: key });
    }
  }

  const detectedFileNamesLower = detectedFiles.map(f => String(f.name).toLowerCase());
  const hasValidAttachment = detectedFileNamesLower.some(fileName => allowedExtensions.some(ext => fileName.endsWith(ext)));

  const isApplication = hasKeyword || hasValidAttachment;

  // Filter and sort to find primary CV file
  const sortedFiles = detectedFiles.filter(file => {
    const fileName = file.name;
    const ext = fileName.substring(fileName.lastIndexOf('.')).toLowerCase();
    const isAllowed = allowedExtensions.includes(ext);
    const hasExclude = excludeKeywords.some(kw => fileName.toLowerCase().includes(kw));
    return isAllowed && !hasExclude;
  }).sort((a, b) => {
    const extA = a.name.substring(a.name.lastIndexOf('.')).toLowerCase();
    const extB = b.name.substring(b.name.lastIndexOf('.')).toLowerCase();
    return extA === '.pdf' ? -1 : extB === '.pdf' ? 1 : 0;
  });

  const primaryFile = sortedFiles[0] || null;
  const primaryAttachment = primaryFile ? { name: primaryFile.name, binary_key: primaryFile.binary_key } : null;
  const fileType = primaryFile ? primaryFile.name.substring(primaryFile.name.lastIndexOf('.') + 1).toLowerCase() : null;
  const validAttachments = sortedFiles.map(file => ({ name: file.name }));

  let reason = isApplication 
    ? "Valid CV email detected" 
    : `Rejected: hasKeyword=${hasKeyword}, hasValidAttachment=${hasValidAttachment}, subject='${subject}', files=${JSON.stringify(detectedFiles.map(f => f.name))}`;

  return {
    json: {
      message_id: email.id || email.messageId || email.threadId || '',
      sender_name: senderName,
      sender_email: senderEmail,
      email_subject: subject,
      email_body: body,
      received_at: date,
      is_application: Boolean(isApplication),
      has_keyword: Boolean(hasKeyword),
      has_valid_attachment: Boolean(hasValidAttachment),
      detected_files: detectedFiles.map(f => f.name),
      reason: reason,
      primary_attachment: primaryAttachment,
      file_type: fileType,
      valid_attachments: validAttachments,
      source: 'gmail'
    },
    binary
  };
});"""

    combined_node = {
        "parameters": {
            "jsCode": js_code
        },
        "id": "node-filter-extract-cv",
        "name": "Filter & Extract CV",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [460, 300]
    }
    new_nodes.append(combined_node)
    data["nodes"] = new_nodes

    # 3. Update connections
    connections = data.get("connections", {})
    
    # Remove references to old nodes and create new connections
    new_connections = {}
    for source_node, targets in connections.items():
        if source_node in ["Extract Email Metadata", "Detect Application & Filter CV"]:
            continue
        new_connections[source_node] = targets

    # Update Gmail Trigger to connect to the new Filter & Extract CV node
    new_connections["Gmail Trigger"] = {
        "main": [
            [
                {
                    "node": "Filter & Extract CV",
                    "type": "main",
                    "index": 0
                }
            ]
        ]
    }

    # Add connections for the new node
    new_connections["Filter & Extract CV"] = {
        "main": [
            [
                {
                    "node": "Is Valid CV Email?",
                    "type": "main",
                    "index": 0
                }
            ]
        ]
    }

    data["connections"] = new_connections

    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("Workflow updated successfully!")

if __name__ == "__main__":
    update_workflow()
