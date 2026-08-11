import ifcopenshell    #importing the open-sourced Building Information Model library
import ifcopenshell.util.element as util  #Here, util is the property set module within ifcopenshell 
import ifcopenshell.util.unit as unit_util #for checking and using the correct unit like millimetre or metre
import ifcopenshell.util.placement as placement_util 


#Loading the residential building IFC model
ifc_file= r"C:\Users\Shannan\Desktop\Msc data science uog\term 3- msc project\bim residential models\ARK_NordicLCA_Housing_Concrete_As-Built_Revit-IFC4X3 original.ifc"
building_model= ifcopenshell.open(ifc_file)


#Structure of code 
#1- 4 functions defined
#2- 15 functions related to the ifc elements important
#3- get_summary function to rerun all the element data into a single dictionary
#4- run the parser file again to check if it works


# This will check for any value in the IFC file since if we are looking for a specific element.
#In revit it may have some other name and archicad have another name so the codes would crash.
def check_pset_value(all_psets, keys):
      for pset in all_psets.values():
            for key in keys:
                  if key in pset and pset[key] is not None:
                        return pset[key]
            return None 

#It will check the door name if it is labelled as exit and even checks all the properties of it.
def emergency_exit(name,psets):
      clear_name= (name or "").lower()
      if any(word in clear_name for word in ["exit","escape","emergency"]):
            return True
      
      for pset in psets.values():
            for key,value in pset.items():
                  if any(word in str(key).lower() or word in str(value).lower()
                         for word in ["exit","escape","emergency"]):
                        return True
            return False 

#This checks for all the words related to the lifts if it is is a evacuation lift     
def possible_evacuation_lifts(name, psets):
      all_evac_words= ["evacuation","fire-lift","firefighter","fire-rated lift","evac lift"]
      lower_name= (name or "").lower()

      if any(word in lower_name for word in all_evac_words):
            return True 
      
      for pset in psets.values():
            for key,value in pset.items():
                  if any(word in str(key).lower() or word in str(value).lower() for word in all_evac_words):
                        return True
                  
            return False 

#It focuses on calculating the 3D matrix using the gloabl X,Y and Z positions for each element
def get_position(element_name, scale):
      if getattr(element_name,"ObjectPlacement",None) is None:
            return None       
      try:
            matrix_name= placement_util.get_local_placement(element_name.ObjectPlacement)
            return (matrix_name[0][3] * scale, matrix_name[1][3] * scale, matrix_name[2][3] * scale)
      except Exception:
            return None
      

#Name of the project in the IFC file uploaded
def load_project_name(building_model):
    project= building_model.by_type("IfcProject")

    if project:
        return project[0].Name or "No Name"
    return "No IFC project name found."

#This gives the list of every room in the file and store as id, name and area
def space_extract(building_model,scale):

    total_spaces=[]

    for space in building_model.by_type("IfcSpace"):
        psets= util.get_psets(space)

        area= check_pset_value(psets,["GrossFloorArea","NetFloorArea","FloorArea","Area"])

        total_spaces.append({
            "id": space.GlobalId,
            "name": space.Name or "No Space name present",
            "total_area": float(area) * (scale **2) if area is not None else None
        })
    return total_spaces

#It looks for all the spaces and filter only the names that are corridor
def each_corridor(building_model,scale):

    total_corridors=[]

    for space in building_model.by_type("IfcSpace"):
        name=space.Name or ""
        clear_name= name.lower()

        if any(word in clear_name for word in ["corridor","hallway","passage","lobby","landing"]):
             psets=util.get_psets(space)
             
             total_width= check_pset_value(psets,["Width","ClearWidth"])
             total_corridors.append({
                  "id": space.GlobalId,
                  "name": name or "Corridor absent",
                  "width": float(total_width) * scale if total_width is not None else None
             })
    return total_corridors

#Ifc Door
def doors(building_model,scale):
    total_doors=[]
     
    for door in building_model.by_type("IfcDoor"):        
        psets= util.get_psets(door)
          
        width = door.OverallWidth or check_pset_value(psets,["ClearWidth","Width","OverallWidth"])
          
        total_doors.append({
               "id": door.GlobalId,
               "name": door.Name or "Any Door",
               "width_m":float(width) * scale if width else None,
               "is_emergency_exit": emergency_exit(door.Name, psets),
               "position": get_position(door,scale)
            })
    return total_doors 

#ifc stairs
def stairs(building_model,scale):
    sr=[]
     
    for stair in building_model.by_type("IfcStair"):
        psets= util.get_psets(stair)

        width = check_pset_value(psets, ["FlightWidth","StairWidth","ClearWidth","Width"])
        sr.append({
               "id": stair.GlobalId,
               "name": stair.Name or "Staircase",
               "width": float(width) * scale if width is not None else None,
               "position": get_position(stair, scale)
                })
    return sr

#Ifc stair flight 
def stair_flight(building_model, scale):
    sf = []
    for flight in building_model.by_type("IfcStairFlight"):
        
        psets = util.get_psets(flight)

        width = check_pset_value(psets, ["Width", "ClearWidth", "NominalWidth", "FlightWidth", "StairWidth"])
        sf.append({
            "id": flight.GlobalId,
            "name": flight.Name or "Stair Flight",
            "width": float(width) * scale if width is not None else None
        })
    return sf

#Ifc Windows
def _windows(model, scale):
    result = []
    for window in model.by_type("IfcWindow"):
        psets = util.get_psets(window)

        width = float(window.OverallWidth) * scale if window.OverallWidth else None

        height = float(window.OverallHeight) * scale if window.OverallHeight else None

        area = width * height if width and height else None

        sill_height = check_pset_value(psets, ["SillHeight", "Sill Height", "CillHeight", "Cill Height"])

        result.append({
            "id": window.GlobalId,
            "name": window.Name or "Window",
            "width": width,
            "height": height,
            "area": area,
            "sill_height": float(sill_height) * scale if sill_height is not None else None
        })
    return result

#Ifc wall
def walls(building_model,scale):     
     wl=[] 

     for wall in building_model.by_type("IfcWall"):

        psets = util.get_psets(wall)

        is_external = check_pset_value(psets, ["IsExternal", "External", "isExternal"])

        fire_rating = check_pset_value(psets, ["FireRating", "Fire Rating", "FireResistance"])
        wl.append({
            "id": wall.GlobalId,
            "name": wall.Name or "No wall mentioned",
            "is_external": bool(is_external) if is_external is not None else None,
            "fire_rating": str(fire_rating) if fire_rating is not None else None,
            "position": get_position(wall, scale)
        })
     return wl

#IFc slabs
def slabs(building_model):
    sbs = []
    
    for slab in building_model.by_type("IfcSlab"):
        psets = util.get_psets(slab)

        slab_type = getattr(slab, "PredefinedType", None)

        fire_rating = check_pset_value(psets, ["FireRating", "Fire Rating", "FireResistance", "REI"])
        sbs.append({
            "id": slab.GlobalId,
            "name": slab.Name or "No name",
            "slab_type": str(slab_type).upper() if slab_type else "NOTDEFINED",
            "fire_rating": str(fire_rating) if fire_rating is not None else None
        })
    return sbs

#ifc space boundaries
def space_boundary(building_model):

    space_bound = []

    for boundary in building_model.by_type("IfcRelSpaceBoundary"):
        related_space = boundary.RelatingSpace

        related_element = boundary.RelatedBuildingElement

        if related_space is None or related_element is None:
            continue

        space_bound.append({
            "space_id": related_space.GlobalId,
            "space_name": related_space.Name or "Unnamed Space",
            "element_id": related_element.GlobalId,
            "element_type": related_element.is_a(),
            "element_name": related_element.Name or "Unnamed Element"
        })
    return space_bound

#Ifc connected elements 
def connected_elements(building_model):
    connected_elem = []

    for connection in building_model.by_type("IfcRelConnectsElements"):
        element_a = connection.RelatingElement
        element_b = connection.RelatedElement

        if element_a is None or element_b is None:
            continue

        connected_elem.append({
            "element_a_id": element_a.GlobalId,
            "element_a_type": element_a.is_a(),
            "element_a_name": element_a.Name or "No name",

            "element_b_id": element_b.GlobalId,
            "element_b_type": element_b.is_a(),
            "element_b_name": element_b.Name or "No name"
        })
    return connected_elem

#Ifc transport elements- for elevators
def transport_elements(building_model, scale):
    elements = []

    for element in building_model.by_type("IfcTransportElement"):
        psets = util.get_psets(element)
        
        predefined_type = getattr(element, "PredefinedType", None)
        
        type_str = str(predefined_type).upper() if predefined_type else "NOTDEFINED"
        
        name_lower = (element.Name or "").lower()

        if "elevator" in type_str or "lift" in type_str or "elevator" in name_lower or "lift" in name_lower:
            category = "elevator"
        elif "escalator" in type_str or "escalator" in name_lower:
            category = "escalator"
        elif "moving" in type_str or "travelator" in name_lower or "walkway" in name_lower:
            category = "moving_walkway"
        else:
            category = "other"

        elements.append({
            "id": element.GlobalId,
            "name": element.Name or "Unnamed Transport Element",
            "category": category,
            "predefined_type": type_str,
            "is_evac_lift": possible_evacuation_lifts(element.Name, psets),
            "position": get_position(element, scale)
        })
    return elements

#Ifc storey
def storeys(building_model, scale):
    str = building_model.by_type("IfcBuildingStorey")
    if not str:
        return []

    entrance_elevation = None
    for storey in str:
        psets = util.get_psets(storey)

        for pset in psets.values():
            if pset.get("EntranceLevel") is True:
                entrance_elevation = storey.Elevation if storey.Elevation is not None else 0.0

    ground_reference_found = entrance_elevation is not None

    if entrance_elevation is None:
        elevations = [s.Elevation for s in str if s.Elevation is not None]
        entrance_elevation = min(elevations) if elevations else 0.0

    all_storeys = []
    for storey in str:
        raw_elevation = storey.Elevation if storey.Elevation is not None else entrance_elevation

        all_storeys.append({
            "id": storey.GlobalId,
            "name": storey.Name or "Unnamed Storey",
            "height_above_ground_m": (raw_elevation - entrance_elevation) * scale,
            "ground_reference_found": ground_reference_found
        })
    return all_storeys

#smoke alarms
def smoke_alarms(building_model, scale):
    smk_alarm = []

    for alarm in building_model.by_type("IfcAlarm"):

        smk_alarm.append({
            "id": alarm.GlobalId,
            "name": alarm.Name or "Smoke Alarm",
            "position": get_position(alarm, scale)
        })
    return smk_alarm

#Fire terminals
def fire_terminals(building_model):
    fire = []
    
    for terminal in building_model.by_type("IfcFireSuppressionTerminal"):
        fire.append({
            "id": terminal.GlobalId,
            "name": terminal.Name or "Fire Suppression Terminal"
        })
    return fire


#This will parse and return all important evacaution scenario elements that will be in a single dictionary
def parser_summary(ifc_file):
     
     building_model= ifcopenshell.open(ifc_file)
     scale = unit_util.calculate_unit_scale(building_model)

     all_drs= doors(building_model,scale)
     all_tspt= transport_elements(building_model,scale)

     return {
          "project_name": load_project_name(building_model),

          "spaces": space_extract(building_model,scale),
          "corridors": each_corridor(building_model,scale),
          "doors": all_drs,
          "stairs": stairs(building_model,scale),
          
          "stair_flights": each_corridor(building_model,scale),
          "windows":_windows(building_model,scale),
          "walls": walls(building_model,scale),
          "slabs": slabs(building_model),
          
          "storeys": storeys(building_model,scale),
          "smoke_alarms": smoke_alarms(building_model,scale),
          "fire_suppression_terminals": fire_terminals(building_model),
          "space_boundaries":space_boundary(building_model),
          
          "connected_elements": connected_elements(building_model),
          "elevators": [t for t in all_tspt if t["category"]=="elevator"],
          "emergency_exits": [d for d in all_drs if d["is_emergency_exit"]]    
     }


final_report= parser_summary(ifc_file)

print("Project Name:", final_report["project_name"])
print("Total Spaces:", len(final_report["spaces"]))
print("Total Corridors:", len(final_report["corridors"]))
print("Total Doors:", len(final_report["doors"]))
print("Total Exits:", len(final_report["emergency_exits"]))
print("Total Stairs:", len(final_report["stairs"]))
print("Total Stair Flights:", len(final_report["stair_flights"]))
print("Total Windows:", len(final_report["windows"]))
print("Total Walls:", len(final_report["walls"]))
print("Total Slabs:", len(final_report["slabs"]))
print("Total Storeys:", len(final_report["storeys"]))
print("Total Smoke Alarms:", len(final_report["smoke_alarms"]))
print("Total Fire Suppression Terminals:", len(final_report["fire_suppression_terminals"]))
print("Total Elevators:", len(final_report["elevators"]))






    



#every ifc object has basic attributes

#Some information is stored as IFC attributes, others are stored in Property sets

#Extract only what is needed 

#Build one dictionary 

