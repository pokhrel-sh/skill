---
name: write-llvm-passes
description: Write, register, test and debug LLVM passes and plugins with the new pass manager, including analysis preservation and use with opt, clang and rustc. Use when a pass plugin fails to load or silently does nothing, PassPlugin.h is not found after an upgrade, opt says unknown pass name, or a pass causes stale-analysis crashes. Not for emitting IR from a front end; see generate-code-with-llvm.
license: MIT
metadata:
  subcategory: middle
  technologies: llvm, c++, cmake
  stage: implement
  level: senior
  environment: any
  tools: opt, clang, lit, filecheck, llvm-reduce, alive-tv
  outputs: pass plugin, lit tests, pipeline registration
  related: generate-code-with-llvm, implement-core-optimization-passes, implement-dataflow-analysis, fuzz-compilers-differentially, analyze-compiler-autovectorization
  version: '1.0'
  provenance: original
---

# Write LLVM passes

End state: a plugin that runs at a chosen point of the pipeline in `opt` and `clang`, reports honestly what it changed, and has FileCheck tests.

Checked against LLVM 22 and 23 headers. The C++ API is unstable: pin one major version and build against exactly the LLVM that will load the plugin.

## Workflow

1. **Write the pass and its registration**:

   ```cpp
   #include "llvm/IR/PassManager.h"
   #include "llvm/Passes/PassBuilder.h"
   #include "llvm/Plugins/PassPlugin.h" // LLVM 21 and older: llvm/Passes/PassPlugin.h
   using namespace llvm;

   struct CountCalls : PassInfoMixin<CountCalls> {
     PreservedAnalyses run(Function &F, FunctionAnalysisManager &) {
       unsigned N = 0;
       for (Instruction &I : instructions(F)) N += isa<CallBase>(I);
       errs() << F.getName() << ": " << N << "\n";
       return PreservedAnalyses::all();
     }
     static bool isRequired() { return true; }
   };

   extern "C" LLVM_ATTRIBUTE_WEAK PassPluginLibraryInfo llvmGetPassPluginInfo() {
     return {LLVM_PLUGIN_API_VERSION, "CountCalls", LLVM_VERSION_STRING, [](PassBuilder &PB) {
       PB.registerPipelineParsingCallback([](StringRef Name, FunctionPassManager &PM,
                                             ArrayRef<PassBuilder::PipelineElement>) {
         if (Name != "count-calls") return false;
         PM.addPass(CountCalls());
         return true;
       });
       PB.registerVectorizerStartEPCallback([](FunctionPassManager &PM, OptimizationLevel) {
         PM.addPass(CountCalls());
       });
     }};
   }
   ```

   Also include `llvm/IR/InstIterator.h`, `llvm/IR/InstrTypes.h` and `llvm/Support/raw_ostream.h`.
2. **Build** with `find_package(LLVM REQUIRED CONFIG)` and `add_llvm_pass_plugin`. Follow `LLVM_ENABLE_RTTI`: distribution builds usually disable it, and a mismatch appears as `undefined symbol: typeinfo for ...` on loading.
3. **Run it by name, then in the pipeline**:

   ```bash
   opt -load-pass-plugin=./libCountCalls.so -passes=count-calls -disable-output in.ll
   clang -O2 -fpass-plugin=./libCountCalls.so -c in.c
   ```

4. **Pick the extension point by need**: pipeline start sees code close to the source; vectoriser start sees simplified loops; optimiser last sees the final IR and is right for instrumentation that must not be optimised away.
5. **Return the truth in `PreservedAnalyses`.** `none()` is always safe. If the control-flow graph is unchanged, preserve `CFGAnalyses`. `all()` after a change leaves stale results, which crash some *other* pass later.

## Pitfalls

- **Nothing happens at `-O0`.** The vectoriser and peephole points do not run there, and clang marks functions `optnone`, which skips passes that are not required. For inspection use `-O0 -Xclang -disable-O0-optnone`.
- **`unknown pass name`** means the plugin was not loaded or the nesting is wrong; a function pass inside a module pipeline is written `function(count-calls)`.
- **Erasing while iterating.** Use `make_early_inc_range`, or collect first. Replace all uses before `eraseFromParent`.
- **Instruction pointers as insertion points are deprecated**; pass a `BasicBlock::iterator`. The iterator also carries the position relative to debug records, which are no longer instructions.
- **Branches changed in LLVM 23**: `BranchInst` is deprecated in favour of `UncondBrInst` and `CondBrInst`, and conditional operand order now follows successor order. Code that used `getOperand` for successors compiles and does the wrong thing.
- **Splitting blocks without updating the dominator tree.** Use the utilities in `BasicBlockUtils.h` with a `DomTreeUpdater`.
- **Function-level passes must not add globals or change other functions**; that needs a module pass.

## Verify

- Write lit tests with `; RUN: opt ... | FileCheck %s`; generate the assertions with `update_test_checks.py`.
- `opt -passes='count-calls,verify'`, and `-verify-each` over a large module, stay silent.
- `-print-changed` shows precisely the intended edits. `-debug-pass-manager` proves that the pass ran and what was invalidated.
- For transformations run `alive-tv before.ll after.ll`, and reduce failures with `llvm-reduce`; `bugpoint` was removed in 23.

## References

- [Writing an LLVM pass](https://llvm.org/docs/WritingAnLLVMNewPMPass.html)
- [Using the new pass manager](https://llvm.org/docs/NewPassManager.html)
- [LLVM release notes](https://llvm.org/docs/ReleaseNotes.html)
