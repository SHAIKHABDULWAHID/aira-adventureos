import AiraWidget from "./components/AiraWidget";

function App() {
  return (
    <div className="min-h-screen bg-orange-50">

      <header className="border-b bg-white px-8 py-5">

        <h1 className="text-2xl font-bold text-orange-600">
          AdventureOS
        </h1>

        <p className="text-sm text-gray-500">
          AIRA Integration Demo
        </p>

      </header>

      <main className="px-6 py-24 text-center">

        <p className="mb-4 text-sm font-semibold tracking-widest text-orange-600">
          AI-POWERED ADVENTURE ASSISTANT
        </p>

        <h1 className="text-5xl font-bold text-gray-900">
          Your next adventure awaits.
        </h1>

        <p className="mx-auto mt-6 max-w-xl text-lg text-gray-500">
          Experience how AIRA can be integrated into
          an existing adventure operator's website.
        </p>

        <div className="mt-8 inline-block rounded-full bg-orange-100 px-5 py-3 text-sm font-medium text-orange-700">
          Try the assistant in the bottom-right corner ↘
        </div>

      </main>

      <AiraWidget />

    </div>
  );
}

export default App;