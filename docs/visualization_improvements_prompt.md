# AI Agent Prompt: Dashboard Visualization Improvements

## Context
You are working on the BufferLab Executive Dashboard (`app3_exec_dashboard_buffer`), a Flask web application that displays buffer strategy analytics. The app uses Chart.js for visualizations and the Accenture dark theme (purple primary `#A100FF`, pink accent `#FF3366`, dark backgrounds).

## Objective
Improve four dashboard visualizations to match professional reference designs. The current implementations are too simplistic and need upgrading to decision-support-quality visuals.

---

## Required Changes

### 1. Frontier Preview Chart (`templates/index.html`, lines 279-308)

**Current**: Bubble chart showing 3 scattered policy points (aggressive, balanced, conservative)

**Desired**: 
- Change to scatter chart with connected **efficiency frontier curve**
- Sort points by x-axis (Buffer Cost) ascending
- Draw a line connecting all points to show the trade-off frontier
- Add "Recommended Policy" annotation pointing to the recommended point
- Keep the same color coding: red for aggressive, amber for balanced, green for conservative

**Implementation**:
```javascript
// Replace bubble chart with scatter + line overlay
type: 'scatter',
datasets: [
    {
        label: 'Policy Points',
        data: frontierData.map(p => ({x: p.x, y: p.y})),
        pointRadius: 10,
        pointBackgroundColor: frontierData.map(p => getStatusColor(p.status))
    },
    {
        label: 'Frontier Curve',
        data: sortedPoints, // Sort by x ascending
        type: 'line',
        borderColor: '#A100FF',
        borderWidth: 2,
        borderDash: [5, 5],
        fill: false,
        pointRadius: 0
    }
]
```

---

### 2. Exposure Used vs Cap Chart (`templates/index.html`, lines 310-333)

**Current**: Doughnut chart showing "Used" and "Remaining" segments

**Desired**:
- Show **only "Used"** segment (single-color donut)
- Remove "Remaining" from legend
- Add **center text** displaying status: "Within Cap" with checkmark OR "Over Cap" with warning
- Use larger center cutout (`cutout: '75%'`)

**Implementation**:
```javascript
type: 'doughnut',
data: {
    labels: ['Used'],
    datasets: [{
        data: [exposureUsed],
        backgroundColor: ['#FF3366'],
        borderWidth: 0
    }]
},
options: {
    cutout: '75%',
    plugins: {
        legend: { display: false }
    }
}
// Add center text using Chart.js plugin or custom afterDraw callback
```

Add center text plugin:
```javascript
const centerTextPlugin = {
    id: 'centerText',
    afterDraw(chart) {
        const ctx = chart.ctx;
        const width = chart.width;
        const height = chart.height;
        ctx.save();
        ctx.font = 'bold 18px Inter';
        ctx.fillStyle = exposureUsed <= exposureCap ? '#00D26A' : '#FF3366';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        const status = exposureUsed <= exposureCap ? '✓ Within Cap' : '⚠ Over Cap';
        ctx.fillText(status, width / 2, height / 2);
        ctx.restore();
    }
};
```

---

### 3. Segmentation Decision Tree (`templates/segments.html`, lines 191-204)

**Current**: 5 plain text boxes in a horizontal grid

**Desired**: Professional flowchart diagram matching the reference image:
- Start with "Inventory Item" rounded rectangle
- Diamond-shaped decision nodes for: LTCR ≥ Threshold?, Fungibility Index Low?, UVR ≥ Threshold?, Square-set Critical?
- Connector arrows with "Yes"/"No" labels
- Terminal boxes: High Risk (purple), Medium Risk/Hybrid (gray+purple), Low Risk (gray)
- Optional callout: "Transition Active? → Apply LSCD Overlay"
- Footer with LTCR equation, UVR equation, and definitions

**Implementation Options**:

**Option A - Pure SVG/CSS** (Recommended for control):
```html
<div class="decision-tree-flowchart">
    <svg viewBox="0 0 900 300">
        <!-- Start node -->
        <rect x="20" y="120" width="100" height="50" rx="10" class="node-start"/>
        <text x="70" y="150" class="node-text">Inventory Item</text>
        
        <!-- Decision diamonds -->
        <polygon points="200,145 250,100 300,145 250,190" class="node-decision"/>
        <text x="250" y="150" class="node-text">LTCR ≥ Threshold?</text>
        
        <!-- Arrows and labels... -->
    </svg>
</div>
```

**Option B - Mermaid.js** (Simpler, less control):
Add to `base.html`:
```html
<script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
```

In `segments.html`:
```html
<div class="mermaid">
flowchart LR
    A([Inventory Item]) --> B{LTCR ≥ Threshold?}
    B -->|Yes| H[High Risk]
    B -->|No| C{Fungibility Index Low?}
    C -->|Yes| M1[Medium Risk]
    C -->|No| D{UVR ≥ Threshold?}
    D -->|Yes| M2[Medium Risk]
    D -->|No| E{Square-set Critical?}
    E -->|Yes| M3[Medium Risk]
    E -->|No| L[Low Risk]
</div>
```

---

### 4. Frontier Scatter Chart (`templates/scenarios.html`, lines 260-280)

**Current**: Bubble chart with 3 policy points

**Desired**: Same as Frontier Preview - add efficiency frontier curve overlay

**Implementation**: Apply the same changes as Frontier Preview (item #1 above)

---

## CSS Additions for Decision Tree

Add to `base.html` or `segments.html`:
```css
.decision-tree-flowchart svg {
    width: 100%;
    max-width: 900px;
    height: auto;
}

.node-start {
    fill: var(--bg-secondary);
    stroke: var(--border-subtle);
    stroke-width: 2;
}

.node-decision {
    fill: transparent;
    stroke: #A100FF;
    stroke-width: 2;
}

.node-terminal-high {
    fill: #A100FF;
}

.node-terminal-medium {
    fill: linear-gradient(135deg, #A100FF 50%, #4A4A4A 50%);
}

.node-terminal-low {
    fill: #4A4A4A;
}

.node-text {
    fill: var(--text-primary);
    font-size: 12px;
    text-anchor: middle;
    dominant-baseline: middle;
}

.arrow-line {
    stroke: var(--text-secondary);
    stroke-width: 2;
    fill: none;
}

.arrow-label {
    fill: var(--text-secondary);
    font-size: 10px;
}
```

---

## Files to Modify

1. `templates/index.html` - Frontier Preview and Exposure charts
2. `templates/segments.html` - Decision Tree flowchart
3. `templates/scenarios.html` - Frontier Scatter chart
4. `templates/base.html` - Add Mermaid.js (if using) and decision tree CSS

---

## Testing

After making changes, verify by:
1. Running `python app.py`
2. Opening `http://localhost:5003/` - Check Frontier Preview and Exposure charts
3. Opening `http://localhost:5003/segments` - Check Decision Tree flowchart
4. Opening `http://localhost:5003/scenarios` - Check Frontier Scatter chart
5. Resize browser to verify responsive behavior

---

## Reference Images Location

The reference images showing desired designs are available in the project artifacts folder. Key features to match:
- **Frontier curves**: Connected line through scatter points, not just isolated bubbles
- **Exposure donut**: Single segment with center status text
- **Decision tree**: Diamond shapes for decisions, rectangular boxes for outcomes, connector arrows with Yes/No labels
