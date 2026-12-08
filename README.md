# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/KPandaK/metaeditor_safetensors/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                                          |    Stmts |     Miss |   Cover |   Missing |
|-------------------------------------------------------------- | -------: | -------: | ------: | --------: |
| metaeditor\_safetensors/controllers/main\_controller.py       |      341 |       88 |     74% |116-123, 134-137, 161-165, 170, 187-188, 199, 212, 242, 259-263, 287-288, 291-306, 309-317, 320-322, 376-392, 396-400, 404-438, 443-444, 447-448, 454, 465-466, 487-489, 496-497, 508, 512, 545, 580 |
| metaeditor\_safetensors/layouts/about\_ui\_layout.py          |      188 |      176 |      6% |31-36, 41-73, 76-198, 201-242, 245-295, 299-360 |
| metaeditor\_safetensors/layouts/main\_ui\_layout.py           |      215 |        0 |    100% |           |
| metaeditor\_safetensors/layouts/thumbnail\_ui\_layout.py      |       14 |        8 |     43% |  9-19, 22 |
| metaeditor\_safetensors/models/metadata.py                    |       50 |        0 |    100% |           |
| metaeditor\_safetensors/models/modelspec.py                   |      192 |       17 |     91% |242-249, 254-261, 267, 273, 275-276, 281, 310, 450 |
| metaeditor\_safetensors/models/settings.py                    |       11 |        0 |    100% |           |
| metaeditor\_safetensors/models/theme.py                       |       73 |        0 |    100% |           |
| metaeditor\_safetensors/services/config\_service.py           |       74 |        1 |     99% |        22 |
| metaeditor\_safetensors/services/hash\_worker.py              |       25 |        3 |     88% |     38-40 |
| metaeditor\_safetensors/services/model\_detection\_service.py |       74 |        5 |     93% |51-55, 102-103 |
| metaeditor\_safetensors/services/modelspec\_service.py        |       53 |       13 |     75% |43-46, 62-65, 68, 82, 88, 98-100 |
| metaeditor\_safetensors/services/safetensors\_service.py      |      170 |        8 |     95% |124, 143-146, 161, 280-281 |
| metaeditor\_safetensors/services/save\_worker.py              |       20 |        0 |    100% |           |
| metaeditor\_safetensors/services/theme\_service.py            |      190 |       18 |     91% |76, 84, 143-144, 224-226, 244-246, 251, 271, 279-280, 288-289, 295-296 |
| metaeditor\_safetensors/services/utility.py                   |       79 |        4 |     95% |25-26, 81, 116 |
| metaeditor\_safetensors/services/widget\_binding\_service.py  |      117 |       22 |     81% |67, 76, 115-116, 137, 166-167, 173-194, 204 |
| metaeditor\_safetensors/views/about\_dialog.py                |       53 |       35 |     34% |17-20, 25-46, 50-60, 63-71, 74-75, 80-81, 84-87 |
| metaeditor\_safetensors/views/main\_view.py                   |      205 |       26 |     87% |77, 262-263, 279-284, 287-291, 294-298, 301-308 |
| metaeditor\_safetensors/views/settings\_dialog.py             |      165 |      137 |     17% |33-42, 47-68, 72-131, 135-150, 154-160, 163-166, 169-178, 181-202, 206-217, 221-226, 230-231, 235-243, 247-256, 260-269, 273-286, 290-298, 302-303 |
| metaeditor\_safetensors/views/thumbnail\_dialog.py            |       18 |       12 |     33% |     10-31 |
| metaeditor\_safetensors/widgets/clickable\_image.py           |       58 |       41 |     29% |34-48, 58-61, 70-73, 77-106, 115-118, 127-130 |
| metaeditor\_safetensors/widgets/collapsible\_section.py       |      144 |       33 |     77% |73, 105-106, 151-155, 163, 179-217, 220, 223 |
| metaeditor\_safetensors/widgets/image\_widget.py              |       99 |       30 |     70% |53, 59-63, 82-89, 96, 116-122, 139-146, 149, 152, 155-166, 173 |
| metaeditor\_safetensors/widgets/optional\_date\_time\_edit.py |       18 |        2 |     89% |     29-30 |
| metaeditor\_safetensors/widgets/status\_widget.py             |      113 |       15 |     87% |16, 166-172, 176-183, 187-189, 193-194, 199 |
| **TOTAL**                                                     | **2759** |  **694** | **75%** |           |


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/KPandaK/metaeditor_safetensors/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/KPandaK/metaeditor_safetensors/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/KPandaK/metaeditor_safetensors/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/KPandaK/metaeditor_safetensors/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2FKPandaK%2Fmetaeditor_safetensors%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/KPandaK/metaeditor_safetensors/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.