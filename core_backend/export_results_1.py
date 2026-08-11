
import json 
from datetime import datetime 
from core_backend.ifc_parser import parser_summary
from core_backend.uk_regulation_checking import check_all_rules
from core_backend.scenario_generation_llm import generate_scenarios,model_label

all_imp_fields=["id","description","ifc_element_type","ifc_element_name",
        "ifc_element_guid","ifc_attribute","regulation_id","regulation_name",
        "regulation_description","regulation_reference","severity",
        "required_manual_review","ai_explanation"]

def final_scenario_data(scenarios, ai_model_used):
    return {
        "title": "Final Evacuation Scenario results",
        "document_source": "UK Approved Document B-Fire safety",
        "ai_model_used": ai_model_used,
        "export_timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_scenarios_generated": len(scenarios),
        "note": "AI-assisted evacuation scenarios."
    }

def export_json(scenarios, ai_model_used="Unknown"):
    final_output={
        "export_info": final_scenario_data(scenarios, ai_model_used),
        "scenarios": [
            {field: s.get(field) for field in all_imp_fields}
            for s in scenarios 
        ]
    }
    return json.dumps(final_output, indent=2, ensure_ascii=False)


ifc_file= r"C:\Users\Shannan\Desktop\Msc data science uog\term 3- msc project\bim residential models\ARK_NordicLCA_Housing_Concrete_As-Built_Revit-IFC4X3 original.ifc"


summary = parser_summary(ifc_file)

flags = check_all_rules(summary, jurisdiction="england")
print(f"{len(flags)} flags found")

scenarios = generate_scenarios(flags, summary)

#print("\nJSON export")
print(export_json(scenarios, ai_model_used=model_label))

