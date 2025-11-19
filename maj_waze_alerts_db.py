import requests
import pandas as pd
import geopandas as gpd
import numpy as np
from shapely.geometry import Point, LineString
import configparser
import time
import os

config = configparser.ConfigParser()
config.read('config.properties')
database_name = config.get('database', 'name', fallback='waze_data')
database_host = config.get('database', 'host', fallback='localhost')
database_port = config.get('database', 'port', fallback='5432')
database_user = config.get('database', 'user', fallback='postgres')
database_password = config.get('database', 'password', fallback='')
ALERTS_CSV = 'waze_alerts_db.csv' 
def json_to_gdf(json_data, columns_gdf):
    """
    Args:
        json_data (list): Lista de diccionarios JSON de Waze.
        columns_gdf (list): Lista de nombres de columnas a extraer del JSON.
    Returns:
        gpd.GeoDataFrame: GeoDataFrame con los datos de Waze.
    """
    df = pd.DataFrame(json_data)
    df = df[columns_gdf]
    type_not_wanted = ['CONSTRUCTION']
    subtype_not_wanted = ['JAM_MODERATE_TRAFFIC', 'JAM_HEAVY_TRAFFIC', 'JAM_STAND_STILL_TRAFFIC',
                          'HAZARD_ON_ROAD_CONSTRUCTION', 'ROAD_CLOSED_CONSTRUCTION']
    df = df[~df['type'].isin(type_not_wanted)]
    df = df[~df['subtype'].isin(subtype_not_wanted)]
    nb_msec_24 = 24 * 60 * 60 * 1000
    df = df[df['pubMillis'] > (time_begin_UNIX - nb_msec_24)]
    df.fillna('', inplace=True)
    df.reset_index(drop=True, inplace=True)
    gdf = df.copy()
    gdf.loc[:, 'geometry'] = df['location'].apply(lambda x: Point(x['x'], x['y']))
    gdf.drop(columns=['location'], inplace=True)
    gdf = gpd.GeoDataFrame(gdf, crs='EPSG:4326', geometry='geometry')
    gdf['timeRecMs'] = int(time_begin_UNIX)
    gdf['timeRec'] = time_begin
    gdf.reset_index(drop=True, inplace=True)
    return gdf
if __name__ == "__main__":
    try:
        waze_url = config.get('waze', 'url', raw=True)
    except (configparser.NoSectionError, configparser.NoOptionError) as e:
        print(f"Error reading Waze URL from config.properties: {e}")
        print("Please make sure config.properties has a [waze] section with a 'url' key.")
        exit()
    url_all = waze_url
    response = requests.get(url_all)
    if response.status_code == 200:
        data = response.json()
        general_infos = pd.DataFrame.from_dict(pd.json_normalize(data))
        time_begin = general_infos['startTime'][0][:11] + \
            str(int(general_infos['startTime'][0][11:13]) + 1) + general_infos['startTime'][0][13:]
        time_begin_UNIX = general_infos['startTimeMillis'].values[0]
        print("Temps de récup: ", time_begin)
        columns_alerts_df = ['uuid', 'city', 'street', 'reportRating', 'reliability', 'confidence', 'type', 'subtype', 'location', 'pubMillis', 'roadType', 'magvar']
        if 'alerts' in general_infos.columns:
            alerts_gdf = json_to_gdf(data['alerts'], columns_alerts_df)
            if os.path.exists(ALERTS_CSV):
                alerts_gdf.to_csv(ALERTS_CSV, mode='a', header=False, index=False)
                print(f"Nuevas alertas agregadas a {ALERTS_CSV}")
            else:
                alerts_gdf.to_csv(ALERTS_CSV, index=False)
                print(f"Alertas guardadas en {ALERTS_CSV}")
    else:
        print(
            f"Error al obtener datos de Waze. Código de estado: {response.status_code}")