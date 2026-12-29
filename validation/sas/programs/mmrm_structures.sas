/* mmrm_structures. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_mmrm_kenward_roger;
  length arm $3 race $25 sex $6;
  input _k $ f1-f4 @@;
  id=_n_;
  arm=ifc(char(_k,1)='T','TRT','PBO');
  race=scan('Asian/Black or African American/White',index('ABW',char(_k,2)),'/');
  sex=ifc(char(_k,3)='M','Male','Female');
  array f f1-f4;
  do v=1 to 4;
  visit=cats('VIS',v);
  fev1=f(v);
  output; end;
  drop f1-f4 _k v;
datalines;
TBF . 39.97105 . 20.48379 PAM . 31.455219 36.878893 48.808095 PBF . 35.986992 . 37.164439 TAF 33.892291 33.746375 . 54.450548 PBM 32.31386 . 46.793614 41.711538 PBM . . 39.024226 . PAF 31.930502 32.909472 . 48.280312 PBM 32.230211 35.910799 45.548976 53.028768 TWM 47.16898 46.642867 . 58.097132 PBF . . 44.976132 . TAF 44.327548 38.978127 43.728624 46.433935 PAM 40.345759 42.765679 40.111549 . TWM . . 53.317914 56.076413 PBM . . 41.908372 . PAM . . 34.656625 39.077915 PAF . 35.89612 . 47.672636 PWF 22.654404 . . 40.853756 TAM 32.60048 33.643288 . 40.922778 TAM 32.148307 46.436039 41.349734 66.303817 TWF . 47.953585 53.973639 . TWM . 56.645436 49.708716 60.404968 TWM 45.98525 51.909105 41.507875 53.427273 PBF 23.868592 35.985632 43.606264 . TWF 29.597733 35.50688 55.429444 52.105298 TWF 31.696437 32.161593 51.04735 55.859866 TWF 49.117058 49.255437 51.722114 69.991277 TBF 22.071687 . 46.083928 52.42288 TBM 37.69466 44.593999 52.088974 58.229606 TBM 37.228242 34.398628 . 36.340121 TAF 45.441816 41.54847 43.921723 61.832429 PAF 27.256556 . 45.651333 . TBM 33.193338 . . 41.668264 TBM 27.127529 31.748579 . 41.600002 PAF 39.452503 32.618234 34.624452 45.905148 TBF 36.177803 39.797956 . 50.082717 TAF . 44.643158 . 39.735288 PWF 34.061643 40.185924 41.175842 57.766694 PAF 38.184603 . 47.198926 . PAF 37.327852 . 43.160484 41.403489 PBM 30.157325 35.843527 40.952495 . PBM . 41.379278 50.173156 45.352258 PBM 39.064909 . . 42.119598 TBF 29.81042 42.570547 47.816515 68.060238 TBM 35.620712 . . . PAF 33.891339 36.428079 37.575189 58.468734 PAM 19.545158 31.135415 40.899551 . TAM 22.188086 41.058565 37.324516 . PBM . 43.124317 41.993491 . PWF 44.030805 38.664171 53.459932 . TAF 29.819483 30.438587 40.180949 . TBF 26.785779 34.551155 . 40.064212 TBF . 43.093287 . 45.715674 PWM 40.749923 44.746345 . . TWF . . . . TAM 40.14674 48.75859 46.434618 . PBM 29.339898 . . 47.931646 TBM . 41.116315 47.058888 52.245991 TWF . 54.142358 50.44618 . TWF 37.536575 . 49.458403 59.128663 TBF 40.312677 39.660494 50.897259 56.131165 TAM 32.829812 46.538373 . 51.812646 PAF . 29.91939 . . PWF . 51.056565 50.500586 64.113879 PBF 32.218433 29.647322 . 45.099187 TAF 39.756592 37.288937 44.801446 65.959197 TAM 33.434394 33.570422 39.915433 49.570977 TWF 38.916343 36.690109 45.66665 52.074314 TWF 42.214112 45.029008 . . PBM 30.983375 44.729319 40.687109 34.715299 PBM 27.307525 37.315845 . 44.829999 TAM 32.93042 44.919114 45.686357 65.987999 TAF 46.6013 40.89786 46.667083 . PWM . . 43.832698 44.116038 PWF 38.296117 . 51.385702 56.209793 PWM . 43.458192 38.387412 56.428179 TWM 39.050495 . . 54.092 TAM 31.405207 46.133296 45.298446 28.069356 TWF . 42.502827 46.453679 64.973663 PAF . . . 43.978467 TAM 35.334664 39.343782 41.276331 . PWM . 39.830584 43.496733 44.06114 PBF 41.437422 . 46.169543 54.240244 TWM 36.618313 42.092723 50.695561 51.725634 PAF . . . 53.899474 PAF . . 39.944202 56.424818 TBF 41.86385 34.564196 38.689268 62.887431 PWM 28.853428 . 49.294955 . PBF 28.740294 . 43.599939 57.386165 PBM 35.368243 43.0611 31.275512 54.132452 PAM 25.970499 . . . TWF . . 51.174933 48.440433 TWF 43.331285 . 55.935464 54.153121 PBM . 40.60252 44.447148 40.54161 PAF 33.955632 . 43.678023 42.760231 PAF . 42.826784 39.59218 . PBF 33.492157 35.392664 . 42.362663 TWM 48.543683 43.943663 . 47.91204 PAM 20.729277 28.005994 40.192554 37.793604 PBM . 36.751772 . . PBF 34.598223 39.320343 40.657019 . TWM . 43.032547 54.657154 . PAF 35.557415 43.702153 42.521569 54.893366 PAF 32.0346 29.451073 45.351381 . PBF 38.73784 . 41.422835 47.323848 TBF . 47.553095 49.06509 . TAF 29.22591 40.081749 45.681416 41.47403 PWF . . 42.519702 69.360987 TWM 42.397601 43.723763 49.476013 51.941884 PBF . 40.591002 39.978332 31.690491 TAM . 37.205173 46.287396 . PWF . . . 41.587205 PBF 32.173647 . 40.693754 . PAM 32.287707 41.762052 40.067675 . PBM 29.142128 39.509888 43.323491 47.167559 PAF 40.930201 42.19406 41.210574 . TBM 38.543302 . 43.963239 42.676516 PBM 22.795836 . . . PAF 31.43559 38.850636 48.242881 . TWM 44.713024 51.853703 . . PAF 30.567569 . . . TBM . . . 59.904726 PAF . . 49.761504 . PWF 47.219851 40.34525 48.297928 . TAF . 44.39634 41.714211 47.37535 PWM 42.03797 37.561003 45.117928 . TAM 34.625296 45.282063 . 63.577605 TBF 35.80878 . . 52.673135 TAF 35.88734 38.732222 46.703613 53.653979 TWM 36.715434 . . . PWM . 41.54317 51.679091 . PAF 27.401304 30.335169 37.730921 29.116683 PAM . 32.088295 41.66067 53.908153 PWM . 35.069371 47.176147 56.493472 PBM . 38.88006 47.540701 43.53705 PBM 31.82054 39.628156 44.955432 21.115431 TWF 34.746714 . . 56.692485 TAF 22.731261 32.500755 42.372055 42.898474 TAM 55.625817 45.389983 52.66743 . TAF . . 34.189306 45.597402 PBF 28.891982 38.461474 . 49.903567 TWM . 44.141668 . 55.24278 TBM . . . . TBF 27.38001 33.632505 . 39.344095 PAF 26.985753 24.04175 42.166482 44.753802 PBM 31.554695 44.426958 44.103434 . TAF . 37.874454 48.318283 50.215199 PAF 41.946152 39.626901 46.697634 . TBM . 43.752548 47.388732 . PAF 32.43412 43.071625 42.995513 53.827588 PWM . . 50.648022 63.44051 PAF 34.48949 40.080562 . 47.46553 TAF . 37.116968 . 36.251199 PBM 29.201705 31.537725 42.356827 64.783525 PBF 32.727572 37.500221 . 57.038615 TAM 36.324751 . 41.467253 59.014109 PWM 30.149703 34.9174 52.138999 58.738393 TBM 35.831845 . . 56.414091 TBM . 43.555933 44.263201 59.255791 TAF 28.473144 47.475808 . . TAM . 46.474831 51.22677 45.827766 PBF . 39.067827 . . PAM 29.995422 . . 54.177956 PWM . 44.557433 . 62.595794 PBF . 35.48396 44.077675 46.57837 TWF 47.679791 . . . TAM 22.154387 . . . PBM 34.277653 36.900588 . 40.542854 PBF 29.09494 37.21768 43.084912 . PWF 27.12174 34.119162 . . TWF . 40.802298 45.892688 43.691526 PAF . 29.228689 . 55.683618 TAF 31.906984 37.310608 40.755459 . TWF 42.194737 44.872277 47.551985 . TBF 50.628943 45.475511 48.62168 . PBF 29.664926 34.57406 . 38.116757 TBM 33.772042 34.261479 . 58.810371 PBM . . 39.881193 . PBM 31.627077 . . 48.220492 TWM 42.588288 . 49.332622 53.743311 PAM 29.718574 30.456515 38.298001 . PAF 36.810396 . 42.350448 39.398605 TBF . . 49.736288 41.580817 TBF 43.58901 40.167615 . . TWF . 41.082056 . 69.374086 PBF . 41.276245 44.761383 39.698155 PWM 38.442959 48.205858 . 35.507349 PBF 32.081528 . . . PBF 44.692561 . 42.186894 . TAF 37.017406 38.269197 49.288057 . TBF 40.459533 45.103365 45.582497 62.969895 TWM 30.782525 . . 44.696667 TWF 32.724907 45.787024 48.748858 84.084487 PAM . 30.194945 36.785734 61.035875 PBM 20.367494 35.224795 37.428471 30.205007 TWF . 49.128616 47.31234 . PAM 19.283885 30.006816 . 49.217682 PBM . . . 40.133534 TBM 42.345344 52.32575 . 69.262536 TWM . . . . PBM 35.703412 41.644543 . 54.250813
;
%start(mmrm_structures,data=camis_mmrm_kenward_roger)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-14 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr solution;
  repeated visit / subject=id type=cs;
run;
%done(cs)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-14 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr solution;
  repeated visit / subject=id type=arh(1);
run;
%done(arh1)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-14 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr solution;
  repeated visit / subject=id type=csh;
run;
%done(csh)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-14 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr solution;
  repeated visit / subject=id type=toeph;
run;
%done(toeph)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-14 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr solution;
  repeated visit / subject=id type=un;
run;
%done(un)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-14 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr(linear) solution;
  repeated visit / subject=id type=ar(1);
run;
%done(ar1 linear)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-14 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr(linear) solution;
  repeated visit / subject=id type=cs;
run;
%done(cs linear)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-14 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr(linear) solution;
  repeated visit / subject=id type=toep;
run;
%done(toep linear)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-10 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr solution;
  repeated visit / subject=id type=ar(1);
run;
%done(ar1)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-10 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr solution;
  repeated visit / subject=id type=toep;
run;
%done(toep)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger ;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr solution;
  repeated visit / subject=id type=ar(1);
run;
%done(ar1 default)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger ;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr solution;
  repeated visit / subject=id type=toep;
run;
%done(toep default)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger ;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr solution;
  repeated visit / subject=id type=cs;
run;
%done(cs default)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-10 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr(firstorder) solution;
  repeated visit / subject=id type=ar(1);
run;
%done(ar1 first order)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-10 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr(firstorder) solution;
  repeated visit / subject=id type=toep;
run;
%done(toep first order)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-10 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr2 solution;
  repeated visit / subject=id type=ar(1);
run;
%done(ar1 kr2)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-10 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr2 solution;
  repeated visit / subject=id type=toep;
run;
%done(toep kr2)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-10 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr(firstorder) solution;
  repeated visit / subject=id type=csh;
run;
%done(csh first order)
%keep(CovParms FitStatistics SolutionF)
proc mixed data=camis_mmrm_kenward_roger convh=1e-10 maxiter=100;
  class arm(ref='PBO') visit id;
  model fev1=arm / ddfm=kr2 solution;
  repeated visit / subject=id type=csh;
run;
%done(csh kr2)
%keep(LSMeans Diffs Tests3)
proc mixed data=camis_mmrm_kenward_roger convh=1e-10 maxiter=100;
  class arm(ref='PBO') race visit id;
  model fev1=race arm visit arm*visit / ddfm=bw;
  repeated visit / subject=id type=cs;
  lsmeans arm arm*visit / diff;
run;
%done(bw cs)
%keep(LSMeans Diffs Tests3)
proc mixed data=camis_mmrm_kenward_roger convh=1e-10 maxiter=100;
  class arm(ref='PBO') race visit id;
  model fev1=race arm visit arm*visit / ddfm=bw;
  repeated visit / subject=id type=ar(1);
  lsmeans arm arm*visit / diff;
run;
%done(bw ar1)
%keep(SolutionF FitStatistics)
proc mixed data=camis_mmrm_kenward_roger convh=1e-15 maxiter=200;
  class arm(ref='PBO') visit id;
  model fev1=arm / solution ddfm=kr(firstorder);
  repeated visit / subject=id type=arh(1);
run;
%done(arh1 first order)
%keep(SolutionF FitStatistics)
proc mixed data=camis_mmrm_kenward_roger convh=1e-15 maxiter=200;
  class arm(ref='PBO') visit id;
  model fev1=arm / solution ddfm=kr(firstorder);
  repeated visit / subject=id type=toeph;
run;
%done(toeph first order)
%keep(LSMeans Diffs Tests3)
proc mixed data=camis_mmrm_kenward_roger convh=1e-13 maxiter=100;
  class arm(ref='PBO') race visit id;
  model fev1=race arm visit arm*visit / ddfm=bw;
  repeated visit / subject=id type=cs;
  lsmeans arm arm*visit / diff;
run;
%done(bw cs tight)
%show
