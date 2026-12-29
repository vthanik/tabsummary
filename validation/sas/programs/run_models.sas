/* run_models. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data run_models;
  length id $8 sex $1 site $3;
  input id trt sex age site base chg8 chg16 chg24 days stopped events severity;
  years=days/365.25;
  if years>. then logyears=log(years);
  months=ceil(days/30.4375);
datalines;
701_1015 1 F 63 701 13 -5 -2 -5 182 0 3 1
701_1023 1 M 64 701 13 -5 -5 -1 28 1 4 2
701_1028 3 M 71 701 3 -1 1 0 180 0 2 1
701_1033 2 M 74 701 7 1 1 0 14 1 0 0
701_1034 3 F 77 701 11 1 3 0 183 0 2 1
701_1047 1 F 85 701 10 4 4 9 26 1 4 2
701_1097 2 M 68 701 56.724138 -2.7241379 -7.7241379 -5.7241379 190 0 10 2
701_1111 2 F 81 701 7 -2 -2 2 10 1 3 2
701_1115 2 M 84 701 10 4 4 0 55 1 9 2
701_1118 1 M 52 701 26 -7 -9 -11 182 0 0 0
701_1130 1 M 84 701 19 -7 -7 -5 183 0 8 1
701_1133 3 F 81 701 13 7 9 5 183 0 4 2
701_1146 3 F 75 701 11 -1 -1 -1 38 1 9 2
701_1148 3 M 57 701 5 1 1 2 182 0 8 2
701_1153 1 F 79 701 48 -1 7 4 175 0 2 1
701_1180 3 M 56 701 30 1 1 1 35 1 8 2
701_1181 3 F 79 701 32 7 7 6 5 1 1 2
701_1188 2 M 71 701 8 0 0 -1 38 1 8 2
701_1192 2 F 80 701 9 3 6 3 183 0 13 2
701_1203 1 F 81 701 22 -2 -2 -6 183 0 1 1
701_1211 2 F 76 701 55 7 7 7 59 1 9 3
701_1234 1 M 69 701 7 0 -2 -1 177 0 0 0
701_1239 3 M 56 701 9 0 -3 -4 181 0 10 2
701_1275 3 M 61 701 12 0 2 2 114 1 15 1
701_1287 3 F 56 701 9 4 -1 -2 183 0 5 1
701_1294 2 M 67 701 9 5 5 0 83 1 5 2
701_1302 3 M 61 701 7 3 3 -1 69 1 23 2
701_1317 2 M 68 701 13 9 -1 5 183 0 7 2
701_1324 2 M 79 701 10 4 0 1 183 0 4 1
701_1341 2 M 51 701 7 -1 -1 -1 22 1 5 2
701_1345 1 F 63 701 13 4 0 6 162 1 0 0
701_1360 3 M 67 701 12 -3 -3 -1 6 1 3 2
701_1363 1 F 81 701 15 3 7 3 182 0 4 1
701_1383 3 F 72 701 11 1 2 -2 184 0 12 2
701_1387 1 F 87 701 44 0 0 15 14 1 2 1
701_1392 1 M 78 701 12 1 6 5 183 0 2 1
701_1415 1 M 85 701 21 5 8 11 183 0 6 1
701_1429 2 F 84 701 33 1 1 1 43 1 0 0
701_1440 1 M 70 701 12 8 3 14 182 0 0 0
701_1442 2 F 57 701 29 7 1 -9 183 0 1 1
701_1444 3 M 63 701 6 2 2 3 39 1 8 2
702_1082 2 F 84 900 9 2 -1 -1 80 1 4 2
703_1042 1 M 64 703 14 -5 -7 -5 183 0 2 1
703_1076 3 M 69 703 6 4 4 4 61 1 6 2
703_1086 2 M 71 703 42 -6 -3 -3 94 1 6 3
703_1096 1 F 81 . . . . . 51 1 0 0
703_1100 1 F 84 703 31 -12 -17 -8 186 0 7 2
703_1119 2 F 81 703 35 -12 -4 -9 114 1 4 3
703_1175 1 M 75 703 61 0.55172414 0.55172414 0.55172414 7 1 0 0
703_1182 2 M 84 703 11 3 3 3 56 1 4 2
703_1197 2 F 76 703 44 -2 -2 -2 14 1 0 0
703_1210 1 F 72 703 23 4 -2 -3 175 0 3 2
703_1258 3 F 78 703 49 -3 -7.9655172 -6.7586207 176 1 5 2
703_1279 2 F 72 . . . . . 22 1 0 0
703_1295 3 F 88 703 19 -1 0 0 150 1 1 2
703_1299 1 F 81 703 5 2 7 6 183 0 7 2
703_1335 3 F 67 703 57 4.5517241 4.5517241 4.5517241 52 1 0 0
703_1379 2 F 81 703 51 2 2.1034483 -11 181 0 0 0
703_1403 3 M 67 . . . . . 2 1 5 2
703_1439 3 F 76 703 25 -1 2 -6 184 0 2 2
704_1008 3 F 76 704 15 6 6 6 40 1 3 3
704_1009 2 M 83 704 22 4 4 4 30 1 6 1
704_1010 1 M 80 704 26 -3 4 4 138 1 7 1
704_1017 3 M 77 704 27 3 3 3 44 1 8 1
704_1025 2 F 81 704 19 6 6 6 28 1 6 2
704_1065 3 M 75 704 21 13 13 13 60 1 10 2
704_1074 3 F 80 704 26 -2 -2 -2 58 1 2 1
704_1093 3 M 79 704 17 4 3 1 95 1 4 1
704_1114 2 M 77 704 21 1 -2 -1 166 1 5 1
704_1120 2 F 71 704 27 3 3 3 62 1 6 2
704_1127 1 F 84 704 19 5 -2 6 181 0 0 0
704_1135 2 F 74 704 19 -3 3 1 198 0 2 3
704_1164 1 F 67 704 21 -5 0 4 198 0 3 1
704_1218 2 F 81 704 22 4 3 2 190 0 1 1
704_1233 1 F 87 704 32 5 6 6 15 1 0 0
704_1241 3 M 86 704 17 2 2 2 46 1 1 1
704_1260 1 F 71 704 25 -1 -1 -1 67 1 0 0
704_1266 3 M 82 704 18 6 6 6 55 1 15 2
704_1323 2 F 68 . . . . . 29 1 4 1
704_1325 2 M 81 704 20 6 12 12 73 1 2 1
704_1332 3 M 80 704 14 -2 -2 -2 68 1 6 2
704_1351 1 M 70 704 17 2 0 1 189 0 4 1
704_1388 1 M 81 704 17 0 1 2 187 0 0 0
704_1435 1 M 74 704 20 1 1 1 54 1 1 1
704_1445 1 M 75 704 8 5 7 7 175 1 1 3
705_1018 1 F 69 . . . . . . 1 0 0
705_1031 2 F 56 705 5 0 3 3 22 1 1 1
705_1059 1 F 66 705 29 -6 -5.7 -1 123 1 1 2
705_1186 1 F 84 . . . . . 19 1 1 2
705_1199 2 M 87 705 10 -2 -2 -2 13 1 2 2
705_1280 3 F 56 705 5 0 1 -1 190 0 1 1
705_1281 3 F 73 705 14 -6 3 3 92 1 3 2
705_1282 1 F 70 705 50 -8 2 6 181 0 0 0
705_1292 2 F 60 705 17 -9 -9 -7 212 0 2 2
705_1303 3 M 72 705 14 2 3 3 15 1 0 0
705_1310 3 F 74 705 27 -1 -1 -1 83 1 2 2
705_1349 1 F 86 705 24 -7 23 0 183 0 4 1
705_1377 3 F 63 . . . . . 22 1 0 0
705_1382 3 M 82 . . . . . . 1 0 0
705_1393 2 F 84 705 20 1 -1 9 148 1 2 3
705_1431 2 F 68 705 19 0 -5 -8 180 0 1 1
706_1041 1 F 64 900 31 4 9.33 4 210 0 7 2
706_1049 3 F 60 900 18 3 3 13 36 1 2 3
706_1384 2 F 74 900 29 2 2 -6 10 1 10 2
707_1037 2 F 72 900 17 3 3 3 5 1 0 0
707_1206 1 M 65 900 21 -1 8 16 181 0 8 2
708_1019 2 M 68 708 25 14 14 14 13 1 5 3
708_1032 2 M 62 708 12 -1 -1 -1 21 1 1 2
708_1084 2 F 73 708 17 2 -1 7 187 0 6 1
708_1087 1 F 74 708 26 2 6 0 189 0 6 1
708_1158 1 F 81 708 18 11 11 11 42 1 2 1
708_1171 1 F 77 708 37 -1 -7 -7 181 0 0 0
708_1178 3 F 77 708 47 -3 -3 -3 99 1 8 3
708_1213 3 F 76 . . . . . 14 1 2 1
708_1216 3 M 78 708 23 4 4 4 37 1 4 1
708_1236 3 F 86 . . . . . 1 1 0 0
708_1253 1 M 61 708 48 1 1 -1 183 0 4 1
708_1272 2 M 82 708 22 3 3 3 45 1 12 3
708_1286 1 F 80 708 38.62069 5.3793103 4.8275862 15.689655 180 0 4 1
708_1296 1 M 57 708 29 1 7 5 182 0 7 1
708_1297 2 M 61 708 12 2 13 13 99 1 3 1
708_1316 1 F 74 708 28 -4 0 -1 191 0 2 1
708_1336 3 M 73 708 30 4 1 4 181 0 7 1
708_1342 1 F 59 708 13 1 -2 -2 182 0 0 0
708_1347 3 F 61 708 18 0 0 0 60 1 8 2
708_1348 2 F 79 708 41 -1 2 -4 193 0 3 1
708_1353 2 F 87 708 26 2 2 2 56 1 3 1
708_1372 3 M 84 . . . . . 8 1 0 0
708_1378 1 M 67 708 19 2 5 -5 148 1 0 0
708_1406 3 F 71 708 24 4 1 3 189 0 2 1
708_1428 2 F 84 708 17 3 3 3 36 1 7 3
709_1001 1 F 76 709 28 6 13 5.7931034 183 0 0 0
709_1007 2 F 54 . . . . . 29 1 4 3
709_1020 2 F 72 709 17 -3 1 -2 183 0 4 1
709_1029 3 M 82 709 26 0 3 9 184 0 16 1
709_1081 2 F 86 709 24 2 0 0 100 1 2 2
709_1088 1 M 69 709 17 0 4 4 181 0 2 1
709_1099 3 F 79 709 25 4 10 13 183 0 8 2
709_1102 2 F 71 709 39.827586 1.2068966 1.2068966 1.2068966 72 1 6 2
709_1168 3 F 72 709 18 -1 -1 -1 56 1 6 2
709_1217 2 M 77 709 25 9 5 5 100 1 11 2
709_1238 3 M 69 709 17 -6 -7 -7 84 1 8 2
709_1259 1 M 82 709 15 6 4 4 139 1 11 3
709_1285 2 M 87 709 29 -4 -4 -4 61 1 6 1
709_1301 1 F 62 709 51 9 12 7 183 0 1 1
709_1306 1 F 60 709 31 -1 2 2 134 1 9 2
709_1309 3 M 65 709 26 3 -3 3 184 0 11 1
709_1312 1 F 68 709 21 5 6 2 183 0 2 1
709_1326 2 F 75 709 43.448276 2.4137931 4.8275862 2.4137931 181 0 6 2
709_1329 3 M 70 709 51 -0.31034483 -0.31034483 -0.31034483 11 1 2 1
709_1339 1 M 81 709 18 -5 -2 -1 184 0 1 2
709_1424 3 M 77 709 30 1 1 1 5 1 1 2
710_1002 2 M 88 710 16 4 4 4 5 1 2 1
710_1006 3 M 77 710 30 6 7 1 181 0 12 2
710_1021 3 M 79 . . . . . 33 1 3 2
710_1027 1 M 83 710 19 -2 4 0 183 0 4 1
710_1045 2 F 83 710 29 2 2 2 72 1 13 2
710_1053 2 F 84 710 15 7 7 7 47 1 4 2
710_1060 1 M 82 710 15 1 2 -1 186 0 8 1
710_1070 3 F 85 710 46 4 3 3 137 1 6 3
710_1077 1 F 76 710 21 1 2 2 183 0 3 1
710_1078 1 F 81 710 25 6 0 6 188 0 0 0
710_1083 1 F 89 . . . . . 11 1 1 3
710_1137 3 F 79 . . . . . 34 1 4 2
710_1142 3 F 76 710 10 1 1 1 19 1 5 2
710_1154 2 M 84 710 49 1 1 1 30 1 2 3
710_1166 2 F 81 710 18 4 4 4 110 1 5 2
710_1183 1 F 80 710 15 -2 -4 -2 183 0 2 2
710_1187 3 F 78 710 36 5 8 1 184 0 1 1
710_1235 2 F 56 710 11 -3 -3 -1 183 0 3 2
710_1249 3 M 79 710 14 1 4 7 183 0 4 2
710_1264 1 M 78 710 32 0 3 3 121 1 9 2
710_1270 2 F 83 710 38 2 2 2 18 1 2 2
710_1271 1 F 86 . . . . . 56 1 5 3
710_1278 3 M 81 710 30 1 1 1 65 1 7 2
710_1300 2 F 78 710 37 2 2 2 63 1 4 2
710_1314 1 F 78 . . . . . 30 1 2 1
710_1315 1 F 83 710 28 4 0 0 130 1 6 2
710_1354 3 M 73 710 17 -1 -2 1 172 0 2 1
710_1358 2 M 82 710 28 5 8 8 146 1 3 1
710_1368 1 F 88 710 42 2 7 4 184 0 4 3
710_1385 2 M 77 710 27 -5 -6 -6 113 1 8 2
710_1408 3 M 80 710 8 2 1 0 189 0 4 1
711_1012 3 F 67 900 28 -5 -5 -4.6666667 27 1 7 2
711_1036 1 M 70 900 25 -5 -7 -1 197 0 4 1
711_1143 2 F 76 900 11 -1 -1 -2 58 1 13 3
711_1433 3 F 84 . . . . . 10 1 1 2
713_1043 2 F 78 713 20 3 5 12 191 0 7 2
713_1073 2 F 74 713 30 1 -1 2 190 0 1 1
713_1106 3 M 74 713 17 -7 -10 -1 188 0 0 0
713_1141 3 M 79 . . . . . 32 1 4 2
713_1179 1 F 64 713 12 4 5 2 181 0 15 2
713_1209 3 F 77 713 16 -1 0 2 180 0 4 2
713_1256 1 M 71 713 47 6 6 10 188 0 2 1
713_1269 1 M 73 713 10 -1 2 4 183 0 6 2
713_1448 2 F 71 713 19 3 -1 -1 118 1 4 2
714_1035 1 F 88 900 25 -3 1 -7 183 0 7 2
714_1068 2 F 79 900 21 7 7 7 62 1 6 2
714_1195 2 M 75 900 25 2 3 -2 181 0 9 3
714_1288 3 M 77 900 25 -7 -1 -4 196 0 9 2
714_1375 1 F 78 900 31 -7 2 0 194 0 8 2
714_1425 3 M 81 900 17 -2 -2 -2 5 1 0 0
715_1085 2 F 77 900 14 7 -2 6 184 0 0 0
715_1107 2 M 65 900 14 4 4 1 71 1 3 2
715_1155 1 F 59 . . . . . 44 1 0 0
715_1207 1 F 78 900 16 7 -3 5 191 0 1 2
715_1319 3 M 65 900 31 0 0 0 17 1 1 2
715_1321 3 F 75 900 8 1 1 1 70 1 4 2
715_1397 1 F 76 900 18 1 -1 6 183 0 0 0
715_1405 2 M 69 900 51 0 0 0 2 1 6 2
716_1024 1 F 87 716 15 3 -3 1 196 0 3 2
716_1026 1 F 73 716 41 9 7 11 198 0 7 1
716_1030 3 F 83 716 24 -3 -3 -3 6 1 0 0
716_1044 1 M 74 716 21 3 -1 9 191 0 3 1
716_1063 2 M 80 716 30 1 -3 12 109 1 7 2
716_1071 3 F 78 716 16 3 3 -4 55 1 3 2
716_1094 2 M 82 716 48 1 1 8.7241379 37 1 3 2
716_1103 2 M 79 716 20 0 6 -2 185 0 5 3
716_1108 1 F 86 716 12 0 0 1 180 0 2 1
716_1151 2 F 83 716 27 3 -2 4 100 1 4 2
716_1157 2 M 85 716 10 10 7 12 185 0 4 1
716_1160 1 F 83 716 15 -3 -3 1 190 0 2 1
716_1167 2 M 68 716 32 -4 -1 -5 187 0 5 2
716_1177 1 M 72 716 5 0 1 0 185 0 0 0
716_1189 3 M 81 716 16 1 4 7 142 1 4 3
716_1229 3 F 73 716 10 6 6 6 40 1 2 2
716_1298 2 F 76 716 36 3 2 9 82 1 6 2
716_1308 1 F 76 716 37 16 16 16 41 1 1 1
716_1311 2 M 78 716 44 2 2 8 131 1 4 2
716_1364 3 F 84 716 19 1 9 4 190 0 2 1
716_1373 3 M 74 716 18 0 0 0 76 1 2 2
716_1418 3 F 80 716 13 3 5 5 200 0 10 2
716_1441 1 M 85 716 12 3 4 8 182 0 1 1
716_1447 3 F 72 716 22 -8 -11 -6 184 0 5 2
717_1004 2 F 80 900 52 2 1 -5 184 0 16 2
717_1109 3 M 84 900 32 2 5 6 183 0 8 1
717_1174 3 M 73 900 17 -4 -7 -2 184 0 6 3
717_1201 1 F 85 900 21 3 3 3 65 1 2 1
717_1344 1 F 64 900 19 5 5 5 63 1 5 2
717_1357 3 M 77 900 37 3 3 5 167 1 8 2
717_1446 2 F 75 900 19 -4 -1 5 184 0 9 2
718_1066 2 F 79 718 23 6 6 17 10 1 4 3
718_1079 2 F 67 718 35 -3 -3 1 43 1 3 3
718_1101 3 M 82 718 42 0 -3 2 165 1 6 1
718_1139 1 M 77 718 40 -2 3 -10 183 0 3 2
718_1150 1 F 73 718 14 4 3 6 192 0 10 2
718_1170 2 F 80 718 20 4 4 5 27 1 6 3
718_1172 1 M 74 718 49 3 3 1 70 1 0 0
718_1250 2 F 82 718 20 9 4 5 133 1 11 2
718_1254 2 M 78 718 25 -2 1 3 184 0 9 2
718_1328 3 M 86 718 40 4 4 5 77 1 4 2
718_1355 1 M 79 718 37 -6 -9 -5 183 0 12 2
718_1371 3 F 69 718 27 1 -3 -3 98 1 6 3
718_1427 3 F 74 718 15 1 1 7 57 1 16 3
;
%start(run_models)
%keep(LSMeans Diffs Tests3 SolutionF CovParms)
proc mixed data=run_models;
  class trt site;
  model chg8=trt base site / solution cl;
  lsmeans trt / cl diff=all;
run;
%done(ancova 8)
%keep(LSMeans Diffs)
proc mixed data=run_models;
  class trt site;
  model chg8=trt base site / solution cl;
  lsmeans trt / cl diff=control('1') adjust=dunnett;
run;
%done(ancova 8 dunnett)
%keep(LSMeans Diffs)
proc mixed data=run_models;
  class trt site;
  model chg8=trt base site / solution cl;
  lsmeans trt / cl diff=all adjust=tukey;
run;
%done(ancova 8 tukey)
%keep(LSMeans Diffs)
proc mixed data=run_models;
  class trt site;
  model chg8=trt base site / solution cl;
  lsmeans trt / cl diff=all om;
run;
%done(ancova 8 observed)
%keep(LSMeans Diffs Tests3 SolutionF CovParms)
proc mixed data=run_models;
  class trt site;
  model chg16=trt base site / solution cl;
  lsmeans trt / cl diff=all;
run;
%done(ancova 16)
%keep(LSMeans Diffs)
proc mixed data=run_models;
  class trt site;
  model chg16=trt base site / solution cl;
  lsmeans trt / cl diff=control('1') adjust=dunnett;
run;
%done(ancova 16 dunnett)
%keep(LSMeans Diffs)
proc mixed data=run_models;
  class trt site;
  model chg16=trt base site / solution cl;
  lsmeans trt / cl diff=all adjust=tukey;
run;
%done(ancova 16 tukey)
%keep(LSMeans Diffs)
proc mixed data=run_models;
  class trt site;
  model chg16=trt base site / solution cl;
  lsmeans trt / cl diff=all om;
run;
%done(ancova 16 observed)
%keep(LSMeans Diffs Tests3 SolutionF CovParms)
proc mixed data=run_models;
  class trt site;
  model chg24=trt base site / solution cl;
  lsmeans trt / cl diff=all;
run;
%done(ancova 24)
%keep(LSMeans Diffs)
proc mixed data=run_models;
  class trt site;
  model chg24=trt base site / solution cl;
  lsmeans trt / cl diff=control('1') adjust=dunnett;
run;
%done(ancova 24 dunnett)
%keep(LSMeans Diffs)
proc mixed data=run_models;
  class trt site;
  model chg24=trt base site / solution cl;
  lsmeans trt / cl diff=all adjust=tukey;
run;
%done(ancova 24 tukey)
%keep(LSMeans Diffs)
proc mixed data=run_models;
  class trt site;
  model chg24=trt base site / solution cl;
  lsmeans trt / cl diff=all om;
run;
%done(ancova 24 observed)
%keep(LSMeans Diffs)
proc mixed data=run_models;
  where trt in (1,2);
  class trt site;
  model chg24=trt base site;
  lsmeans trt / cl diff;
run;
%done(ancova 24 pairs)
%keep(NObs OverallANOVA FitStatistics ModelANOVA)
proc glm data=run_models;
  class trt site;
  model chg24=trt base site / ss3;
run;
quit;
%done(ancova 24 fit)
%keep(LSMeans Diffs Tests3 Slices)
proc mixed data=run_models;
  class trt sex;
  model chg24=trt sex trt*sex base age;
  lsmeans trt trt*sex / cl diff;
run;
%done(interaction)
%keep(ParameterEstimates FitStatistics)
proc reg data=run_models;
  model chg24=base age / vif clb;
run;
quit;
%done(vif)
%keep(LSMeans Diffs Tests3)
proc mixed data=run_models;
  class trt;
  model chg24=trt;
  lsmeans trt / cl diff adjust=tukey;
run;
%done(groups)
%keep(Diffs)
proc mixed data=run_models;
  class trt;
  model chg24=trt;
  lsmeans trt / cl diff=control('1') adjust=dunnett;
run;
%done(groups dunnett)
%keep(WilcoxonTest KruskalWallisTest)
proc npar1way data=run_models wilcoxon correct=no;
  where trt in (1,2);
  class trt;
  var severity;
run;
%done(severity 12)
%keep(WilcoxonTest KruskalWallisTest)
proc npar1way data=run_models wilcoxon correct=no;
  where trt in (1,3);
  class trt;
  var severity;
run;
%done(severity 13)
%keep(ModelANOVA ParameterEstimates CLoddsWald CLoddsPL OddsRatiosWald GlobalTests FitStatistics Association LackFitChiSq LackFitPartition RSquare)
proc logistic data=run_models;
  class trt(ref='1') sex(ref='F') / param=ref;
  model stopped(event='1')=trt age sex / rsquare lackfit clodds=both plconv=1e-10 gconv=1e-20 xconv=1e-13 maxiter=60;
  oddsratio trt / diff=all cl=wald;
run;
%done(logistic)
%keep(LSMeans Diffs)
proc logistic data=run_models;
  class trt sex / param=glm;
  model stopped(event='1')=trt age sex / gconv=1e-20 xconv=1e-13 maxiter=60;
  lsmeans trt / ilink cl diff exp;
run;
%done(logistic means)
%keep(LSMeans)
proc logistic data=run_models;
  class trt sex / param=glm;
  model stopped(event='1')=trt age sex / gconv=1e-20 xconv=1e-13 maxiter=60;
  lsmeans trt / ilink cl om;
run;
%done(logistic means observed)
%keep(ModelANOVA ParameterEstimates)
proc logistic data=run_models;
  class trt(ref='1') sex(ref='F') / param=glm;
  model stopped(event='1')=trt sex trt*sex age / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(logistic interaction)
%keep(ParameterEstimates OddsRatios ModelANOVA)
proc logistic data=run_models;
  class trt(ref='1') sex(ref='F') / param=ref;
  model stopped(event='1')=trt / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(logistic trt alone)
%keep(ParameterEstimates OddsRatios ModelANOVA)
proc logistic data=run_models;
  class trt(ref='1') sex(ref='F') / param=ref;
  model stopped(event='1')=age / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(logistic age alone)
%keep(ParameterEstimates OddsRatios ModelANOVA)
proc logistic data=run_models;
  class trt(ref='1') sex(ref='F') / param=ref;
  model stopped(event='1')=sex / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(logistic sex alone)
%keep(ModelANOVA ParameterEstimates ContrastTest CLoddsWald CumulativeModelTest OddsRatiosWald FitStatistics)
proc logistic data=run_models descending;
  class trt(ref='1') sex(ref='F') / param=ref;
  model severity=trt age sex / clodds=wald gconv=1e-20 xconv=1e-13 maxiter=60;
  contrast 'Low - High' trt 1 -1;
  oddsratio trt / diff=all cl=wald;
run;
%done(ordinal)
%keep(ModelANOVA ParameterEstimates ContrastTest HazardRatios GlobalTests FitStatistics)
proc phreg data=run_models;
  class trt(ref='1') sex(ref='F') / param=ref;
  model days*stopped(0)=trt age sex / ties=efron gconv=1e-20 xconv=1e-13 maxiter=60;
  hazardratio trt / diff=all cl=both;
  hazardratio age / cl=both;
  hazardratio sex / diff=all cl=both;
  contrast 'Low - High' trt 1 -1;
run;
%done(cox efron)
%keep(ModelANOVA ParameterEstimates ContrastTest HazardRatios GlobalTests FitStatistics)
proc phreg data=run_models;
  class trt(ref='1') sex(ref='F') / param=ref;
  model days*stopped(0)=trt age sex / ties=breslow gconv=1e-20 xconv=1e-13 maxiter=60;
  hazardratio trt / diff=all cl=both;
  contrast 'Low - High' trt 1 -1;
run;
%done(cox breslow)
%keep(ModelANOVA ParameterEstimates ContrastTest HazardRatios GlobalTests FitStatistics)
proc phreg data=run_models;
  class trt(ref='1') sex(ref='F') / param=ref;
  model days*stopped(0)=trt age sex / ties=exact gconv=1e-20 xconv=1e-13 maxiter=60;
  hazardratio trt / diff=all cl=both;
  contrast 'Low - High' trt 1 -1;
run;
%done(cox exact)
%keep(ModelANOVA ParameterEstimates ContrastTest HazardRatios GlobalTests FitStatistics)
proc phreg data=run_models;
  class trt(ref='1') sex(ref='F') / param=ref;
  model days*stopped(0)=trt age sex / ties=discrete gconv=1e-20 xconv=1e-13 maxiter=60;
  hazardratio trt / diff=all cl=both;
  contrast 'Low - High' trt 1 -1;
run;
%done(cox discrete)
%keep(ModelANOVA ParameterEstimates ContrastTest HazardRatios GlobalTests FitStatistics)
proc phreg data=run_models;
  class trt(ref='1') sex(ref='F') / param=ref;
  model months*stopped(0)=trt age sex / ties=exact gconv=1e-20 xconv=1e-13 maxiter=60;
  hazardratio trt / diff=all cl=both;
  contrast 'Low - High' trt 1 -1;
run;
%done(cox months exact)
%keep(ModelANOVA ParameterEstimates ContrastTest HazardRatios GlobalTests FitStatistics)
proc phreg data=run_models;
  class trt(ref='1') sex(ref='F') / param=ref;
  model months*stopped(0)=trt age sex / ties=discrete gconv=1e-20 xconv=1e-13 maxiter=60;
  hazardratio trt / diff=all cl=both;
  contrast 'Low - High' trt 1 -1;
run;
%done(cox months discrete)
%keep(ModelANOVA ParameterEstimates HazardRatios GlobalTests FitStatistics)
proc phreg data=run_models;
  class trt(ref='1') / param=ref;
  model days*stopped(0)=trt age / ties=efron gconv=1e-20 xconv=1e-13 maxiter=60;
  strata sex;
  hazardratio trt / diff=all;
run;
%done(cox strata)
%keep(ParameterEstimates LSMeans Diffs ModelFit Type3)
proc genmod data=run_models;
  class trt(ref='1') sex(ref='F');
  model events=trt age sex / dist=poisson link=log offset=logyears type3 wald converge=1e-12;
  lsmeans trt / cl diff exp;
run;
%done(poisson)
%keep(LSMeans)
proc genmod data=run_models;
  class trt(ref='1') sex(ref='F');
  model events=trt age sex / dist=poisson link=log offset=logyears converge=1e-12;
  lsmeans trt / cl exp om;
run;
%done(poisson observed)
%keep(ParameterEstimates LSMeans Diffs ModelFit Type3)
proc genmod data=run_models;
  class trt(ref='1') sex(ref='F');
  model events=trt age sex / dist=poisson link=log offset=logyears type3 wald converge=1e-12 scale=pearson;
  lsmeans trt / cl diff exp;
run;
%done(poisson pearson)
%keep(ParameterEstimates LSMeans Diffs ModelFit Type3)
proc genmod data=run_models;
  class trt(ref='1') sex(ref='F');
  model events=trt age sex / dist=poisson link=log offset=logyears type3 wald converge=1e-12 scale=deviance;
  lsmeans trt / cl diff exp;
run;
%done(poisson deviance)
%keep(ParameterEstimates LSMeans Diffs ModelFit Type3)
proc genmod data=run_models;
  class trt(ref='1') sex(ref='F');
  model events=trt age sex / dist=negbin link=log offset=logyears type3 wald converge=1e-12;
  lsmeans trt / cl diff exp;
run;
%done(negative binomial)
%keep(LSMeans)
proc genmod data=run_models;
  class trt(ref='1') sex(ref='F');
  model events=trt age sex / dist=negbin link=log offset=logyears converge=1e-12;
  lsmeans trt / cl exp om;
run;
%done(negative binomial observed)
%keep(ParameterEstimates LSMeans Diffs)
proc glimmix data=run_models;
  class trt(ref='1') sex(ref='F');
  model events=trt age sex / dist=negbin link=log offset=logyears solution cl ddfm=none;
  lsmeans trt / cl diff ilink;
  nloptions gconv=1e-14 fconv=0 absgconv=1e-11 maxiter=200 technique=newrap;
run;
%done(negative binomial expected)
data _long;
  set run_models;
  array c chg8 chg16 chg24;
  do visit=8,16,24;
  change=c(visit/8);
  if change>. and visit*7<=days+28 then output; end;
  keep id trt sex age site base visit change;
run;
%keep(CovParms FitStatistics Tests3 LSMeans Diffs)
proc mixed data=_long convh=1e-12 maxiter=100;
  class id trt visit site;
  model change=trt visit trt*visit base base*visit site / ddfm=kr;
  repeated visit / subject=id type=un;
  lsmeans trt*visit / diff cl;
run;
%done(mmrm kr)
%keep(CovParms FitStatistics Tests3 LSMeans Diffs)
proc mixed data=_long convh=1e-12 maxiter=100;
  class id trt(ref='1') visit site;
  model change=trt visit trt*visit base base*visit site / ddfm=satterthwaite;
  repeated visit / subject=id type=un;
  lsmeans trt*visit / diff cl;
run;
%done(mmrm satterthwaite)
%keep(CovParms FitStatistics Tests3 LSMeans Diffs)
proc mixed data=_long convh=1e-12 maxiter=100;
  class id trt visit site;
  model change=trt visit trt*visit base base*visit site / ddfm=bw;
  repeated visit / subject=id type=un;
  lsmeans trt*visit / diff cl;
run;
%done(mmrm bw)
%keep(PearsonCorr SpearmanCorr FisherPearsonCorr FisherSpearmanCorr)
proc corr data=run_models pearson spearman fisher;
  var base age chg24;
run;
%done(correlations)
proc means data=run_models noprint nway;
  class trt;
  var stopped years;
  output out=_t sum=x t n=n;
run;
data _u;
  set _t;
  if x>0 then low=cinv(0.025,2*x)/2/t; else low=0;
  high=cinv(0.975,2*x+2)/2/t;
  rate=x/t;
  posterior=(x+1)/(n+2);
  plow=quantile('beta',0.025,x+1,n-x+1);
  phigh=quantile('beta',0.975,x+1,n-x+1);
  above=1-cdf('beta',0.5,x+1,n-x+1);
  drop _type_ _freq_;
run;
%lines(_u,one group,exact)
%show
