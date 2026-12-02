# Root includes this file from uc-library/CMakeLists.txt after integrating payload.
get_filename_component(q04_formatter_repo "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)
set(q04_formatter_test "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/queue04_formatter_lifecycle")
set(q04_formatter_runtime "${q04_formatter_repo}/temp/test-work/queue04_formatter_lifecycle")
set(q04_formatter_python "${CMAKE_CURRENT_SOURCE_DIR}/.venv/bin/python")
file(MAKE_DIRECTORY "${q04_formatter_runtime}/compiler-tmp")
add_library(queue04_formatter_provider_anchor OBJECT "${q04_formatter_test}/ProviderAnchor.cpp")
target_link_libraries(queue04_formatter_provider_anchor PRIVATE presonus_rm_components)
target_compile_options(queue04_formatter_provider_anchor PRIVATE -O0)
# GNU link options precede ordinary test objects. Exact original production D0
# definitions must win over the weak definitions emitted by the replay compiler.
set(q04_formatter_objects "$<FILTER:$<TARGET_OBJECTS:presonus_common_objects>,INCLUDE,/(PreDelayFormatter|SubDelayFormatter|DelayTimeFormatter|FilterFreqFormatter|FilterGainFormatter|StereoSpreadFormatter)\\.cpp\\.o$>")
add_test(NAME queue04_formatter_lifecycle_native
  COMMAND "${q04_formatter_python}" -B "${q04_formatter_test}/canonical_check.py" native
    --fixtures "${q04_formatter_test}/fixtures.json" --bindings "${q04_formatter_test}/BINDINGS.json"
    --native "${q04_formatter_test}/native_v2.py" --packet "${q04_formatter_test}/context"
    --expansion "${q04_formatter_test}/context/SYMBOL-IDENTITIES.json"
    --out "${q04_formatter_runtime}/native.json")
set_tests_properties(queue04_formatter_lifecycle_native PROPERTIES
  WORKING_DIRECTORY "${q04_formatter_repo}" RUN_SERIAL TRUE
  ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1;TMPDIR=${q04_formatter_runtime}/compiler-tmp;TMP=${q04_formatter_runtime}/compiler-tmp;TEMP=${q04_formatter_runtime}/compiler-tmp")
foreach(q04_role IN ITEMS client server)
  set(q04_target "queue04_formatter_lifecycle_${q04_role}")
  add_executable(${q04_target} "${q04_formatter_test}/Replay.cpp" $<TARGET_OBJECTS:queue04_formatter_provider_anchor>)
  add_dependencies(${q04_target} presonus_common_objects)
  target_compile_definitions(${q04_target} PRIVATE OPTIMIZED_PRODUCTION=1)
  target_compile_options(${q04_target} PRIVATE -O3)
  target_link_options(${q04_target} PRIVATE ${q04_formatter_objects} -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm "-Wl,-Map=$<TARGET_FILE:${q04_target}>.map")
  if(q04_role STREQUAL "client")
    target_link_libraries(${q04_target} PRIVATE presonus_cs18_components)
  else()
    target_link_libraries(${q04_target} PRIVATE presonus_rm_components)
  endif()
  add_test(NAME ${q04_target}
    COMMAND "${q04_formatter_python}" -B "${q04_formatter_test}/canonical_check.py" host
      --exe "$<TARGET_FILE:${q04_target}>" --role "${q04_role}"
      --fixtures "${q04_formatter_test}/fixtures.json" --bindings "${q04_formatter_test}/BINDINGS.json"
      --map "$<TARGET_FILE:${q04_target}>.map"
      --object-root "${CMAKE_CURRENT_BINARY_DIR}/CMakeFiles/presonus_common_objects.dir/src/Presonus/Mixer"
      --out "${q04_formatter_runtime}/${q04_role}.json")
  set_tests_properties(${q04_target} PROPERTIES WORKING_DIRECTORY "${q04_formatter_repo}"
    DEPENDS queue04_formatter_lifecycle_native
    ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1;TMPDIR=${q04_formatter_runtime}/compiler-tmp;TMP=${q04_formatter_runtime}/compiler-tmp;TEMP=${q04_formatter_runtime}/compiler-tmp")
endforeach()
