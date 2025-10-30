# French College Data Explorer
# Aupiais--Berthy Loéiz Ingé 2 - BIOINF
## Project Overview
This Streamlit application provides an interactive exploration of French middle school (collège) data, revealing patterns in educational access, demographics, and institutional characteristics across France.s

## Data Story Narrative
**Problem**: Understanding the distribution and characteristics of French educational institutions to inform policy decisions and identify educational inequalities.

**Analysis**: Interactive dashboard exploring geographic distribution, public/private balance, priority education zones (REP/REP+), and student demographics.

**Insights**: Regional disparities in educational access, concentration of priority education zones, and demographic patterns across different administrative levels.

**Implications**: Data-driven insights for educational policy, resource allocation, and regional development planning.

## Dataset
- **Source**: [data.gouv.fr - Effectifs d’élèves en collège](https://www.data.gouv.fr/datasets/effectifs-deleves-par-niveau-sexe-langues-vivantes-1-et-2-les-plus-frequentes-par-college-date-dobservation-au-debut-du-mois-doctobre-chaque-annee/)
- **License**: Open License 2.0
- **Coverage**: French middle schools with detailed breakdowns by grade level, gender, and geographic location

## Features
- Interactive geographic maps at multiple administrative levels
- Dynamic charts with filtering capabilities
- Comprehensive data quality analysis
- Detailed data preparation documentation
- Export functionality for filtered datasets

## Installation & Setup

### Prerequisites
- Python 3.8 or higher
- pip package manager

### Installation Steps
1. Download this repository
2. Navigate to the project directory
3. Install dependencies:
```bash
pip install -r requirements.txt
```

### Running the Application
```bash
streamlit run app.py
```

The application will open in your default web browser at `http://localhost:8501`

## Project Structure
```
Project/
├── app.py                 # Main Streamlit application
├── requirements.txt       # Python dependencies
├── README.md             # This file
├── data/                 # Data files
│   ├── fr-en-college-effectifs-niveau-sexe-lv.csv
│   └── geo/              # Geographic data (GeoJSON files)
├── sections/             # Application pages
│   ├── home.py          # Landing page
│   ├── dashboard.py     # Main interactive dashboard
│   └── data_preparation.py # Data cleaning documentation
└── utils/               # Utility functions
    ├── data_loader.py   # Data loading and caching
    ├── helpers.py       # UI and chart helpers
    ├── io_file.py       # File I/O operations
    ├── map_utils.py     # Geographic visualization utilities
    └── prep.py          # Data cleaning and preparation
```

## Usage Guide

### Navigation
Use the sidebar to navigate between three main sections:
1. **Home**: Project overview and quick statistics
2. **Dashboard**: Interactive exploration with filters and visualizations
3. **Data Preparation**: Documentation of data cleaning process

### Filtering Data
The dashboard provides multiple filtering options:
- **Geographic**: Academy, region, department
- **Institutional**: Public/private, REP status, school type
- **Temporal**: School year selection
- **Educational**: Grade levels

### Visualizations
- **Geographic Maps**: Choropleth maps showing institutional density
- **Bar Charts**: Rankings and comparisons across regions
- **Distribution Charts**: Student population patterns
- **Pie Charts**: Categorical breakdowns (public/private, REP status)

## Data Quality & Limitations

### Data Processing
- **Missing Values**: Geographic codes for overseas territories filled using domain knowledge
- **Duplicates**: No duplicate records found in the dataset
- **Validation**: REP status harmonization and data type optimization

### Known Limitations
- Data represents a snapshot at the beginning of each school year (October)
- Some overseas territories may have different administrative structures
- Private school data may have different collection methodologies

## Technical Implementation

### Performance Optimizations
- `@st.cache_data` for data loading and processing
- Pre-aggregated geographic data for mapping
- Efficient filtering using pandas operations

### Accessibility Features
- Meaningful chart titles and axis labels
- Color schemes with good contrast
- Hover tooltips for additional context
- Mobile-responsive layout

## Key Insights

1. **Geographic Disparities**: Significant variation in educational infrastructure density across regions
2. **Overseas Territories**: Higher concentration of priority education zones (REP+)
3. **Public-Private Balance**: Regional variations in private school availability
4. **Urban-Rural Divide**: Clear patterns in school sizes and student populations

## Future Enhancements
- Integration with additional educational datasets
- Longitudinal trend analysis across multiple years
- Advanced statistical modeling for predictive insights
- Integration with demographic and economic indicators

