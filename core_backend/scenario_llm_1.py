import os 
import uuid 
from dotenv import load_dotenv 
from langchain_mistralai import ChatMistralAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
import sys
from core_backend.ifc_parser import parser_summary
from core_backend.uk_regulation_checking import check_all_rules

load_dotenv() 

def select_llm():
    mistral_key= os.getenv("MISTRAL_API_KEY") or os.getenv("mistral")

    if mistral_key:
        model_name= os.getenv("MISTRAL_MODEL","mistral-small-latest")
        temperature = float(os.getenv("MISTRAL_TEMPERATURE","0.3"))

        return ( 
            ChatMistralAI(
                model=model_name,
                api_key=mistral_key,
                temperature=temperature,
                max_tokens=400
            ),
            f"{model_name} (Mistral AI)"
        )
    
    raise RuntimeError(
        "No LLM API key found in .env file."
    )

llm, model_label= select_llm()

template_prompt=PromptTemplate(
    all_input_variables=[
        "issue","element_type","element_name","element_id","reg_id","reg_name","reg_description",
        "reg_reference","severity","total_spaces","total_doors","total_stairs","total windows","total_exits"
    ],
    template=""" This is an NLP-assisted evacuation scenario suggestion residential building model 
check against the regulation documents.
    
After checking the regulations, it has found out the following violations:

Violation : {issue}

Ifc Building element:
-Type : {element_type}
-Name: {element_name}
-Ifc Guid: {element_id}
-Attribute : {attribute}

Regulation:
-ID : {reg_id}
-Name: {reg_name}
-Description : {reg_description}
-Reference : {reg_reference}
-Severity: {severity}

Building details:
-Total spaces: {total_spaces}
-Total doors: {total_doors}
-Total stairs: {total_stairs}    
-Total windows: {total_windows}    
-Emergency_exits: {total_exits}    
    
"""
)

output_parser=StrOutputParser()
chain = PromptTemplate | llm | output_parser

#This will convert the regulatiosn flags into a dictionary with the scenario.
def generating_the_scenario(flags, summary):

    return [building_scenarios(flag,summary) for flag in flags]

#Here, it tells about the manual reviwew flags that are not confirmed violations since 
#there is nothing for the LLM to explain with the IFC data.
def building_scenarios(flag,summary):

    all_rules=flag["rule"]
    requires_manual_review= flag.get("requires_manual_review",False)

    if requires_manual_review:
        explanation=(
            f"{all_rules['description']} This cannot be confirmed automatically"
            f"from the IFC model- a qualified assessor should verify this"
            f"against {all_rules['doc_reference']}."
        )
    else:
        explanation= final_chain(flag, summary)


    return {
        "id": "SCN-" + str(uuid.uuid4())[:8].upper(),

        "description": flag["issue"],

        "ifc_element_type": flag["element_type"],
        "ifc_element_name": flag["element_name"],
        "ifc_element_guid": flag["element_id"],
        "ifc_attribute": flag["attribute"],

        "regulation_id": all_rules["unique_id"],
        "regulation_name": all_rules["regulation_name"],
        "regulation_description": all_rules["description"],
        "regulation_reference": all_rules["doc_reference"],
        "severity": all_rules["severity_level"],

        "requires_manual_review": requires_manual_review,
        "AI_explanation": explanation,

        "selected": True # It means the user interface checkbox state is selected for exporting by default
    }

def final_chain(flag,summary):

    rule= flag["rule"]

    chain_input={
        "issue": flag['issue'],
        "element_type": flag["element_type"],
        "element_name": flag["element_name"],
        "element_id": flag["element_id"],
        "attribute": flag["attribute"],
        "reg_id": rule["unique_id"],
        "reg_name": rule["regulation_name"],
        "reg_description": rule["description"],
        "reg_reference": rule["doc_reference"],
        "severity": rule["severity_level"],

        "total_spaces": len(summary.get("spaces", [])),
        "total_doors": len(summary.get("doors", [])),
        "total_stairs": len(summary.get("stairs", [])),
        "total_windows": len(summary.get("windows", [])),
        "total_exits": len(summary.get("emergency_exits", []))
    }

    try: 
        result= chain.invoke(chain_input)
        return result.strip()
    except Exception as e:

        print(f"LLM error: {e}")
        return (
            f"AI explanation is not possible for this scenario."
            f"Regulation {rule['unique_id']} ({rule['regulation_name']})"
            f"was violated as described above."
            f"See {rule['doc_reference']} for guidance."
        )

#Checking and running the llm code to see if it give the AI explanation for the validated scenarios
if __name__ == "__main__":
    
    ifc_path = sys.argv[1] if len(sys.argv) > 1 else (
        r"C:\Users\Shannan\Desktop\Msc data science uog\term 3- msc project"
        r"\bim residential models\ARK_NordicLCA_Housing_Concrete_As-Built_Revit-IFC4X3 original.ifc"
    )

    summary=parser_summary(ifc_path)

    flags=check_all_rules(summary, jurisdiction="england")

    print(f"{len(flags)} flags found")

    if not flags:
        print("No flags found since the ifc file may be complaint or attributes are missing.")
    else: 
        print("\n Testing the output with the first flag to reduce the waste of API call.")

        each_scenario=building_scenarios(flags[1], summary)

        print("The evacuation scenario with AI explanation has been built successfully:")
        print(f"Unique ID : {each_scenario['id']}")
        print(f"Regulation : {each_scenario['regulation_id']} — {each_scenario['regulation_name']}")
        print(f"IFC Element : {each_scenario['ifc_element_type']} — {each_scenario['ifc_element_name']}")
        print(f"Attribute : {each_scenario['ifc_attribute']}")
        print(f"Severity : {each_scenario['severity']}")
        print(f"\nAI Explanation:\n {each_scenario['AI_explanation']}")

    







