# Root includes after promoting the hash-bound formatter10 proposal.
get_filename_component(f10_root "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)
set(f10_tests "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/formatter_d0")
set(f10_tools "${CMAKE_CURRENT_SOURCE_DIR}/tools/recovery")
set(f10_python "${CMAKE_CURRENT_SOURCE_DIR}/.venv/bin/python")
foreach(f10_class IN ITEMS ChDelayFormatter ChGainFormatter ChHPFFormatter EarlyRefFormatter GeqFreqFormatter)
  set(f10_object "${CMAKE_CURRENT_BINARY_DIR}/CMakeFiles/presonus_common_objects.dir/src/Presonus/Mixer/${f10_class}.cpp.o")
  foreach(f10_role IN ITEMS client server)
    set(f10_target "formatter10_${f10_class}_${f10_role}")
    set(f10_scratch "${f10_root}/temp/test-work/formatter10/${f10_class}/${f10_role}")
    file(MAKE_DIRECTORY "${f10_scratch}/compiler-tmp")
    add_executable(${f10_target} "${f10_tests}/${f10_class}/Replay.cpp")
    add_dependencies(${f10_target} presonus_common_objects)
    target_compile_options(${f10_target} PRIVATE -O0 -fno-lto -UNDEBUG)
    # The canonical production object precedes weak driver definitions.
    target_link_options(${f10_target} PRIVATE "${f10_object}" -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm "-Wl,-Map=$<TARGET_FILE:${f10_target}>.map")
    if(f10_role STREQUAL "client")
      target_link_libraries(${f10_target} PRIVATE presonus_cs18_components ${CMAKE_DL_LIBS})
    else()
      target_link_libraries(${f10_target} PRIVATE presonus_rm_components ${CMAKE_DL_LIBS})
    endif()
    foreach(f10_mode IN ITEMS format symbols native host)
      add_test(NAME ${f10_target}_${f10_mode}
        COMMAND "${f10_python}" -B "${f10_tools}/formatter_d0_acceptance.py" ${f10_mode}
          --root "${f10_root}" --inputs "${f10_tests}/NATIVE_INPUTS.json" --bindings "${f10_tests}/BINDINGS.json"
          --driver "${f10_tests}/${f10_class}/Replay.cpp" --object "${f10_object}"
          --scratch "${f10_scratch}" --class ${f10_class} --role ${f10_role}
          --exe "$<TARGET_FILE:${f10_target}>" --out "${f10_scratch}/${f10_mode}.json")
      set_tests_properties(${f10_target}_${f10_mode} PROPERTIES WORKING_DIRECTORY "${f10_root}" RUN_SERIAL TRUE
        ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1;TMPDIR=${f10_scratch}/compiler-tmp;TMP=${f10_scratch}/compiler-tmp;TEMP=${f10_scratch}/compiler-tmp")
    endforeach()
    set_tests_properties(${f10_target}_host PROPERTIES DEPENDS "${f10_target}_symbols;${f10_target}_native;${f10_target}_format")
    add_test(NAME ${f10_target}_binding COMMAND "${f10_python}" -B "${f10_tools}/formatter_d0_canonical_binding.py"
      --root "${f10_root}" --object "${f10_object}" --exe "$<TARGET_FILE:${f10_target}>" --class ${f10_class} --role ${f10_role}
      --integration "${CMAKE_CURRENT_SOURCE_DIR}/validation/integration.json" --out "${f10_scratch}/canonical-binding.json")
    set_tests_properties(${f10_target}_binding PROPERTIES WORKING_DIRECTORY "${f10_root}" RUN_SERIAL TRUE DEPENDS ${f10_target}_host)
  endforeach()
endforeach()
