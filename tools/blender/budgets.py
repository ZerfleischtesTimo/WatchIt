"""Dreiecks-Obergrenzen je Modellname (ab 22.12.2026, reicherer Stil). Geht allen anderen BUDGET-Tabellen vor (validate_models.py liest sie als Text).
Eintrag nur, wo die Vorgabe der Gruppe nicht passt."""
BUDGET = {
    # Turm und Bauteile (assets_style.py, assets_build.py): Daecher stehen einmal je Turm und tragen einzelne Schindeln
    "SM_Bld_RoofPyramid": 18000, "SM_Bld_RoofPyramidHoles": 18000, "SM_Env_UtilityPole": 2500,
    "SM_Build_roof_pyramid": 9000, "SM_Build_roof_gable": 9000, "SM_Build_roof_corrugated": 7500, "SM_Build_roof_deck": 4000, "SM_Build_roof_pitched": 4200,
    "SM_Build_wall_porch": 1400, "SM_Build_wall_porch_rail": 1700, "SM_Build_wall_stone": 3000, "SM_Build_wall_window_small_Stone": 3000, "SM_Build_wall_window_large_Stone": 3000, "SM_Build_wall_door_frame_Stone": 3000, "SM_Prop_CornerStone": 900, "SM_Prop_CornerLogs": 1200,   # Steine einzeln gebrochen
    "SM_Build_wall_window_small_Logs": 2300, "SM_Build_wall_door_frame_Logs": 2300, "SM_Build_wall_window_small_Shingles": 1500,   # je Haus wenige; volle Rundstaemme um die Oeffnung
    "SM_Build_stair_spiral": 3800, "SM_Build_util_pulley": 2200, "SM_Build_util_flower_box": 2000,   # hoechstens wenige je Turm
    # Werkzeuge, Trag-Gegenstaende, Figur, Pickup (assets_tools.py, assets_character.py, assets_vehicle.py): nah vor der Kamera bzw. nur einmal in der Karte
    "SM_Tool_Axe": 3400, "SM_Tool_Pickaxe": 3200, "SM_Tool_Hammer": 3700, "SM_Tool_SawBow": 4200, "SM_Tool_Flashlight": 4500, "SM_Tool_Rod": 5700,
    "SM_Tool_BinocularsOld": 5400, "SM_Tool_Binoculars8x": 5800, "SM_Tool_SpottingScope": 7000, "SM_Tool_HandheldRadio": 5000,
    "SM_Tool_CameraPhoto": 5200, "SM_Tool_PaintBrush": 4300, "SM_Tool_PaintRoller": 3900, "SM_Tool_StencilSet": 2400,
    "SM_Item_Berries": 8000, "SM_Item_Cloth": 2900, "SM_Item_Electronics": 2900, "SM_Item_FishCooked": 2900, "SM_Item_FishRaw": 2900,
    "SM_Item_Fuel": 2900, "SM_Item_Glass": 2900, "SM_Item_MetalSheet": 2900, "SM_Item_MushroomPan": 2900, "SM_Item_Mushrooms": 6500,
    "SM_Item_Paint": 2900, "SM_Item_Pancakes": 2900, "SM_Item_Plank": 2900, "SM_Item_Ration": 2900, "SM_Item_Scrap": 2900,
    "SM_Item_SmallParts": 2900, "SM_Item_Stone": 2900, "SM_Item_Wood": 2900,
    "SM_Prop_RangerTent": 17500, "SM_Prop_StoreShed": 9000, "SM_Prop_CampTable": 14000, "SM_Prop_ChopPlace": 12000, "SM_Prop_LanternPost": 6000, "SM_Prop_Backpack": 6000, "SM_Char_Ranger": 28000, "SM_Veh_Pickup": 30000,
    # Am Wasser (assets_lake.py): je einmal in der Welt
    "SM_Env_Jetty": 15000, "SM_Env_Rowboat": 7500, "SM_Env_LakeHut": 11000, "SM_Env_Footbridge": 9000,
    # Aussenteile (assets_yard.py): Zaun und Wege stehen in langen Reihen, die Birne haengt zu Dutzenden an der Kette
    "SM_Build_fence_wood": 1500, "SM_Build_fence_gate": 1500, "SM_Build_fence_gate_Leaf": 1500, "SM_Build_path_stones": 1500, "SM_Build_path_gravel": 1500,
    "SM_Furn_lamp_post": 5000, "SM_Furn_lamp_mast": 5000, "SM_Furn_bench_wood": 5000, "SM_Furn_picnic_table": 5000, "SM_Prop_StringBulb": 120,
    # Einrichtung (assets_furn.py) und Lager, Sammelstellen, Werkplatz, Kochstelle, Vorratskiste (assets_camp/work/cozy/crate.py): einzeln, nah betrachtet
    "SM_Furn_bed_wood": 7300, "SM_Furn_hammock": 4800, "SM_Furn_radio_station": 9500, "SM_Furn_map_table": 7500, "SM_Furn_firefinder_stand": 6200,
    "SM_Furn_stove_wood": 6200, "SM_Furn_shelf_wall": 8600, "SM_Furn_fireproof_chest": 4100, "SM_Furn_armchair": 5100, "SM_Furn_lightning_stool": 4400,
    "SM_Furn_rug_round": 4300, "SM_Furn_curtains": 6000, "SM_Furn_lamp_oil": 3200, "SM_Furn_lamp_string": 4700, "SM_Furn_tape_player": 4400,
    "SM_Furn_hat_rack": 4600, "SM_Furn_trophy_shelf": 8000, "SM_Furn_wall_clock": 3600, "SM_Furn_weather_station": 3800, "SM_Furn_monitor_desk": 8900,
    "SM_Furn_chair_wood": 3000, "SM_Furn_table_small": 3000, "SM_Furn_plant_pot": 3000, "SM_Furn_photo_frame": 3000, "SM_Furn_photo_large": 3000,
    # Einrichtung fuer eigene Haeuser (assets_home.py)
    "SM_Furn_vase_flowers": 3500, "SM_Furn_bread_board": 3500, "SM_Furn_coffee_set": 3500, "SM_Furn_fruit_bowl": 3500, "SM_Furn_book_stack": 3500,
    "SM_Furn_candle_group": 3500, "SM_Furn_table_radio": 3500, "SM_Furn_globe_desk": 3500, "SM_Furn_place_setting": 3500, "SM_Furn_fern_bowl": 3500, "SM_Furn_wash_set": 3500,   # Kleinzeug (assets_small.py)
    "SM_Furn_table_long": 7000, "SM_Furn_stool": 3500, "SM_Furn_bookshelf": 7000, "SM_Furn_wardrobe": 7000, "SM_Furn_kitchen_counter": 7000, "SM_Furn_fireplace": 7000,
    "SM_Furn_rocking_chair": 7000, "SM_Furn_floor_lamp": 3500, "SM_Furn_rug_long": 3500, "SM_Furn_writing_desk": 7000, "SM_Furn_dresser": 7000,
    "SM_Prop_FieldCot": 4400, "SM_Prop_FieldRadio": 5900, "SM_Res_BranchPile": 3900, "SM_Res_LumberStack": 3900, "SM_Res_ScrapPile": 6000,
    "SM_Res_JunkCrate": 5300, "SM_Res_BerryBush": 4600, "SM_Res_MushroomSpot": 4000, "SM_Prop_Sawhorse": 3300, "SM_Prop_StorageCrate": 4600,
    "SM_Prop_StorageCrateFull": 6400, "SM_Prop_Workbench": 11500, "SM_Prop_DropCrate": 6000, "SM_Prop_NoticeBoard": 7300, "SM_Prop_TrailBoard": 16500, "SM_Prop_WashLine": 9600,
    "SM_Prop_CurioAmmonite": 3000, "SM_Prop_CurioCrystal": 1200, "SM_Prop_CurioCompass": 2600, "SM_Prop_CurioBear": 1500, "SM_Prop_CurioFeathers": 1500, "SM_Prop_CurioSnowglobe": 3200,
    "SM_Prop_CurioMug": 1500, "SM_Prop_CurioTin": 4200, "SM_Prop_CurioStump": 3800,   # Schatzsuche (assets_curio.py), aus der Naehe betrachtet
    "SM_Prop_CookTripod": 5100, "SM_Prop_GrillGrate": 4600, "SM_Prop_SupplyCrate": 3800, "SM_Prop_OilLantern": 3000, "SM_Prop_Campfire": 4300,
    "SM_Prop_LogSeat": 3000, "SM_Res_LooseStones": 3000,
    # Garten und Platz (assets_garden.py): wenige je Lager; Wuchsstufen und Fahne kommen im Spiel zu Hochbeet bzw. Mast dazu
    "SM_Furn_raised_bed": 5000, "SM_Furn_wood_stack": 5000, "SM_Furn_signpost": 5000, "SM_Furn_flagpole": 5000, "SM_Furn_sun_sail": 5000,
    "SM_Furn_birdhouse": 5000, "SM_Furn_mailbox": 5000, "SM_Prop_MailLetters": 400, "SM_Prop_MailFlag": 300, "SM_Furn_planter": 5000, "SM_Furn_grill_stone": 5000,
    "SM_Prop_FootingA": 1600, "SM_Prop_FootingB": 1600, "SM_Prop_FootingPier": 900, "SM_Prop_DoorStep": 1600, "SM_Prop_FluePipe": 500, "SM_Prop_FlueCap": 1400,
    "SM_Prop_GardenStage1": 1800, "SM_Prop_GardenStage2": 1800, "SM_Prop_GardenStage3": 1800, "SM_Prop_Flag": 3000,
    "SM_Furn_fire_bowl": 4000, "SM_Furn_hot_tub": 9000, "SM_Furn_swing_bench": 4000, "SM_Prop_SwingSeat": 7500, "SM_Furn_rose_arch": 10500, "SM_Furn_wind_chime": 3000,
    "SM_Prop_WindChime": 1500, "SM_Furn_rain_barrel": 5000, "SM_Furn_bird_bath": 3000, "SM_Build_fence_drystone": 2200,   # Feierabend (assets_patio.py)
    "SM_Furn_chicken_coop": 11500, "SM_Furn_cat_basket": 10500, "SM_Prop_Egg": 300, "SM_Item_Eggs": 6500, "SM_Item_FriedEggs": 3600,
}
