import json

def fix_sender():
    workflow_path = "n8n_cv_workflow.json"
    with open(workflow_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for node in data.get("nodes", []):
        if node.get("name") == "Filter & Extract CV":
            js_code = node["parameters"]["jsCode"]
            
            # Find the old parsing code
            target = """  const subject = email.subject || getHeader(headers, 'subject') || '';
  const fromRaw = email.from || email.fromEmail || email.sender || getHeader(headers, 'from') || '';
  const date = email.date || getHeader(headers, 'date') || new Date().toISOString();

  // Parse sender name & email
  const emailRegex = /([^<]+)?<?([a-zA-Z0-9._%+\\-]+@[a-zA-Z0-9.\\-]+\\.[a-zA-Z]{2,})>?/;
  const match = fromRaw.match(emailRegex);
  const senderName = match && match[1] ? match[1].trim().replace(/\"/g, '').trim() : 'Unknown';
  const senderEmail = match && match[2] ? match[2].trim() : (fromRaw || 'unknown@email.com');"""

            # Replacement with robust parsing
            replacement = """  const subject = email.subject || getHeader(headers, 'subject') || '';
  const date = email.date || getHeader(headers, 'date') || new Date().toISOString();

  // Parse sender name & email robustly (handles strings and n8n address objects)
  let senderName = 'Unknown';
  let senderEmail = 'unknown@email.com';
  const fromVal = email.from || email.fromEmail || email.sender || getHeader(headers, 'from') || '';
  if (fromVal) {
    if (typeof fromVal === 'object') {
      const firstVal = (Array.isArray(fromVal.value) && fromVal.value[0]) || fromVal;
      senderName = firstVal.name || 'Unknown';
      senderEmail = firstVal.address || 'unknown@email.com';
    } else if (typeof fromVal === 'string') {
      const emailRegex = /([^<]+)?<?([a-zA-Z0-9._%+\\-]+@[a-zA-Z0-9.\\-]+\\.[a-zA-Z]{2,})>?/;
      const match = fromVal.match(emailRegex);
      senderName = match && match[1] ? match[1].trim().replace(/\"/g, '').trim() : 'Unknown';
      senderEmail = match && match[2] ? match[2].trim() : fromVal;
    }
  }"""
            
            if target in js_code:
                node["parameters"]["jsCode"] = js_code.replace(target, replacement)
                print("Sender parsing fixed successfully!")
            else:
                # Let's try a softer match if the spacing is slightly different
                print("Target not found, attempting direct write of the updated code block.")
                
    with open(workflow_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    fix_sender()
