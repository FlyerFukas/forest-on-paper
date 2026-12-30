# Method

What the program computes, step by step. Comments in the code refer to the equation numbers on this page.

- Sections 1 to 4: wildfire priority
- Section 5: fire weather model
- Section 6: indices
- Section 7: record and satellite

How each map layer was made is written in the map ("How was this computed?") and in `data/map/layer_catalog.csv`.

## 1. Six criteria (`criteria.py`)

| Group | Criterion | Definition | Unit |
|---|---|---|---|
| past fire | `burned_area` | burned natural land, mean of EFFIS and MODIS, mean of 2016-2026, share of the region | % per year |
| climate | `fire_weather` | mean Fire Weather Index of June to August, 2016-2026 | index |
| climate | `dryness` | August SPEI-3 with the sign turned, mean of 2016-2026 | index |
| vegetation | `forest_loss` | mean yearly tree cover loss 2019-2025, share of the 2018 forest | % per year |
| vegetation | `green_area` | satellite forest and grassland, other mapped green land and protected areas | % |
| human | `people_near_forest` | log10(1 + people per km2 in the 5 x 5 km around forest cells) | log |

A higher value raises the priority in all six. Grid values v become region values by the mean weighted with the overlap areas a:

    x_r = sum(a_rg v_g) / sum(a_rg)                                                            (1)

Burned area, with region area A:

    Y_r = 100 / (11 A_r) * sum over years of (EFFIS_rt + MODIS_rt) / 2                         (2)

Green area joins satellite green land u, other mapped green land o and protected areas k. Their overlap is not known, so they are treated as independent:

    G_r = 1 - (1 - u_r) (1 - o_r) (1 - k_r)                                                    (3)

Regions where forest covers less than 5 % or less than 50 km2 are not ranked, because the two forest criteria need forest. With the included tables 1,078 of 1,241 regions remain.

## 2. Score of a region (`priority.py`)

    z_rj = (x_rj - min_j) / (max_j - min_j)                                                    (4)

    P_r = product over groups of s_ri ^ w_i,   sum of w_i = 1                                  (5)

s is the group score. In a group with two criteria it is their weighted mean. Because the groups are multiplied, a group score of zero gives a priority of zero, whatever the other groups say. With the included tables this applies to every region without burned natural land.

## 3. Weights (`weights.py`)

`data/literature/` has the weights of nine AHP studies for climate, vegetation and human factors, and of three studies for past fire. Topography is left out and the rest is scaled to one. In draw k

    w(k) = ( e_k , (1 - e_k) * sum over studies of lambda_m(k) q_m )                           (6)

q_m are the three shares of study m. The coefficients lambda(k) come from a Dirichlet distribution with all parameters equal to one. The share of past fire e_k is a mixture of its own studies, made in the same way. The split inside a group is drawn from Dirichlet(1, 1). The output is

    pi_r = share of the draws in which region r is among the first 10 %                        (7)

This is a rank acceptability index as in SMAA-2 ([Lahdelma and Salminen 2001](https://doi.org/10.1287/opre.49.3.444.11220)), summed over the first ranks, with weights limited to what the studies cover. Classes: definite (0.9 or more), probable (0.5), depends on weights (0.1), not a priority.

A second, single score uses fixed weights: the geometric means of the shares, passed through a pairwise matrix and its principal eigenvector (AHP). `priority.effective_shares` uses it to divide the variance of the log score among the groups:

    S_i = cov(w_i ln s_ri , ln P_r) / var(ln P_r)                                              (8)

## 4. TOPSIS (`topsis.py`)

The same criteria and weight draws go through TOPSIS: vector normalisation, distances d+ and d- to the best and the worst values, closeness d- / (d+ + d-). The index builder of the map offers TOPSIS too, but on layers scaled between two fixed limits, so its scores differ from these.

## 5. Fire weather model (`weather.py`)

    E[ Y_rt ] = exp( alpha_r + beta x_rt )                                                     (9)

Y is burned natural land in km2, alpha the fixed effect of the region, and x the deviation of the weather from the region's mean in standard deviations within regions. The model is estimated by Poisson pseudo-maximum likelihood ([Santos Silva and Tenreyro 2006](https://doi.org/10.1162/rest.88.4.641)) with the region effects conditioned out. Standard errors are clustered by country. The p value comes from 999 random orders of the years, applied to all regions together.

`main_effect` returns the effect with five variants: two shorter periods, one without the two largest fire years, one with year fixed effects and errors clustered by country and year, and one with equal weight for every region. `left_out_year` is the fall in the Poisson deviance when each year is predicted from the others. `single_measures` repeats the model for ten weather measures, one at a time.

## 6. Indices (`indices.py`, in the browser `map/score.js`)

Every layer is scaled to 0-1 between two limits and cut off outside them. If a high value is bad, the scale is turned around. Layers in which a few regions are hundreds of times larger than the rest are scaled as log10(1 + x). A layer with several years enters with its mean.

| Index | Layers and starting weights (minus: a high value lowers the score) |
|---|---|
| Forest | forest area 21, forest loss -20, burned area (MODIS) -21, dryness -19, people near forest -19 |
| Green | forest area (Copernicus) 21, grassland (Copernicus) 19, protected area 20, change in tree cover 21, built-up land -19 |
| Farming | cropland 30, precipitation 13, soil moisture 12, long drought -16, water scarcity -16, highest temperature -13 |
| Heat and drought | summer temperature 29, humidity -17, precipitation -17, dryness 20, long drought 17 |
| Water stress | water scarcity 26, nitrogen pollution 31, precipitation -18, long drought 25 |
| Fire | burned area 18, fire weather 11, dryness 11, forest loss 14, green area 14, people near forest 32 |
| Human pressure | population density 17, built-up land 18, urban population 33, nitrogen pollution 32 |

The fire index multiplies (weighted geometric mean) with the literature weights of section 3, between the smallest and largest value of the regions with enough forest. The other six use TOPSIS: the distance to the worst case divided by the sum of the distances to the worst and the best case. Their starting weights come from CRITIC ([Diakoulaki et al. 1995](https://doi.org/10.1016/0305-0548(94)00059-H)), which gives more weight to layers that vary more and repeat the others less.

Limits: the green index uses the 5th and 95th percentile of the regions of the EU and Turkey. Forest, farming, heat and drought, water stress and human pressure use the same percentiles of the regions of the whole world, so that a score means the same on every continent. These world limits and the CRITIC weights are given as numbers in `data/map/`; they cannot be computed from the tables of this repository.

## 7. Record and satellite (`records.py`)

Forest: official forest area of 2020 and forest area of the JRC map of 2020, both divided by the same region area. The difference is given in percentage points. Fire: officially recorded burned area and the mean of EFFIS and MODIS, summed over the years in which the record has a value. A region is marked if the satellites show at least 10 km2 and more than three times the record. Rank correlations give tied regions their average rank.

## Keep in mind

- Fires under 30 ha are left out of the EFFIS part, and MODIS misses most of them. Tree cover loss includes felling.
- The weather grids are about 25 km wide, so small regions share cells.
- Population is for 2020 and counts residents only.
- Fire fighting capacity and vulnerability are not criteria.
- Adding or removing regions changes the scale in (4) and with it the scores.
