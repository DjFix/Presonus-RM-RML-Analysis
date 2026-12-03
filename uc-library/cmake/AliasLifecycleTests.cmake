# Root promotes this proposal, then includes it from uc-library/CMakeLists.txt.
get_filename_component(alias_life_root "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)
set(alias_life_data "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/alias_lifecycle")
set(alias_life_python "${CMAKE_CURRENT_SOURCE_DIR}/.venv/bin/python")
set(alias_life_tool "${CMAKE_CURRENT_SOURCE_DIR}/tools/recovery/alias_lifecycle_check.py")
set(alias_life_object "${CMAKE_CURRENT_BINARY_DIR}/CMakeFiles/presonus_rm_objects.dir/src/Presonus/AliasComponent.cpp.o")
set(alias_life_scratch "${alias_life_root}/temp/test-work/alias_lifecycle")
file(MAKE_DIRECTORY "${alias_life_scratch}/compiler-tmp")
add_executable(alias_lifecycle_replay "${alias_life_data}/Replay.cpp")
add_dependencies(alias_lifecycle_replay presonus_rm_objects)
target_compile_options(alias_lifecycle_replay PRIVATE -O0 -fno-inline -fno-lto -UNDEBUG)
# Select the existing canonical destructor definitions before weak driver COMDATs.
target_link_options(alias_lifecycle_replay PRIVATE "${alias_life_object}" "-Wl,-Map=$<TARGET_FILE:alias_lifecycle_replay>.map")
target_link_libraries(alias_lifecycle_replay PRIVATE presonus_rm_components)
foreach(alias_life_mode IN ITEMS format symbols native replay binding)
  set(alias_life_extra)
  if(alias_life_mode STREQUAL "binding")
    set(alias_life_extra --integration "${CMAKE_CURRENT_SOURCE_DIR}/validation/integration.json")
  endif()
  add_test(NAME alias_lifecycle_${alias_life_mode}
    COMMAND "${alias_life_python}" -B "${alias_life_tool}" ${alias_life_mode}
      --root "${alias_life_root}" --data "${alias_life_data}" --object "${alias_life_object}"
      --scratch "${alias_life_scratch}" --exe "$<TARGET_FILE:alias_lifecycle_replay>"
      --out "${alias_life_scratch}/${alias_life_mode}.json" ${alias_life_extra})
  set_tests_properties(alias_lifecycle_${alias_life_mode} PROPERTIES
    WORKING_DIRECTORY "${alias_life_root}" RUN_SERIAL TRUE
    ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1;TMPDIR=${alias_life_scratch}/compiler-tmp;TMP=${alias_life_scratch}/compiler-tmp;TEMP=${alias_life_scratch}/compiler-tmp")
endforeach()
set_tests_properties(alias_lifecycle_replay PROPERTIES DEPENDS "alias_lifecycle_format;alias_lifecycle_symbols;alias_lifecycle_native")
set_tests_properties(alias_lifecycle_binding PROPERTIES DEPENDS alias_lifecycle_replay)
