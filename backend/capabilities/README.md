# User Capabilities

Drop capability folders here. Each folder must contain a `capability.yaml`:

```yaml
id: my-capability
name: My Capability
version: "1.0.0"
author: Your Name
description: What this capability does
category: coding   # coding | research | data | docs | general
icon: "X"
tools:
  - name: my_tool
    description: What this tool does
```

Then click **Hot Reload** in Settings → Capabilities (or POST /api/capabilities/reload).
