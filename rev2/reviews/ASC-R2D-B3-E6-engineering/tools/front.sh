set -ex
cd power
"$CAM" front_bounds.py
"$CAM" recovery.py article > ../results/restart47.csv
"$CAM" check_article.py ../results/band47.csv
"$CAM" cross.py ../results/cross47.csv
"$CAM" fall.py ../results/fall47.csv
"$CAM" startup.py
